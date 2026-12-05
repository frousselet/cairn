# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
"""Web forms of module 10 (business continuity).

Four rules hold for every form here:

**No form writes a stamped or derived field** : the validation and approval
stamps, the exercise dates of a plan, the activation and stand-down stamps
and the achieved recovery time of an activation are written by the models.
The state only changes through the lifecycle bar.

**Pickers offer what the user may select** (``ScopedFormMixin``), linkable
targets plus what the record already holds (RG-BCM-20).

**A frozen record renders frozen** : an analysis or a plan past its draft
(RG-BCM-04, RG-BCM-08) and an exercise past *Planned* (RG-BCM-12) open with
every field disabled and refuse to validate.

**Creation is short** : a creation form asks for six fields at most; the rest
is completed on the record, whose page lists what it still needs.
"""

from django import forms
from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _

from compliance.constants import FindingType
from context.widgets import ScopeTreeWidget
from core.lifecycle import linkable_or_linked
from core.modal_forms import CreationFormMixin, ScopedFormMixin, Step, SteppedFormMixin, pick_among_active_people

from .constants import (
    ACTIVATION_ACTIVE,
    BIA_DRAFT,
    EXERCISE_PLANNED,
    MAX_FREQUENCY_MONTHS,
    PLAN_ACTIVE,
    PLAN_DRAFT,
    ImpactCategory,
    ImpactScore,
    LogEntryKind,
)
from .models import BiaEntry, BusinessImpactAnalysis, ContinuityExercise, ContinuityPlan, RecoveryStep
from .models.bia import time_window_errors

FORM_WIDGET_ATTRS = {"class": "form-control"}
SELECT_ATTRS = {"class": "form-select"}
MULTISELECT_ATTRS = {**SELECT_ATTRS, "size": 5}
HOURS_ATTRS = {**FORM_WIDGET_ATTRS, "min": 0, "step": "0.25"}

# The finding types a partial or failed exercise raises (RG-BCM-15).
RAISABLE_FINDING_TYPES = (
    FindingType.MAJOR_NON_CONFORMITY,
    FindingType.MINOR_NON_CONFORMITY,
    FindingType.OBSERVATION,
)


def _date_widget():
    return forms.DateInput(attrs={**FORM_WIDGET_ATTRS, "type": "date"}, format="%Y-%m-%d")


def _textarea(rows=3):
    """A plain-text area : the shell turns every other ``textarea.form-control``
    into a rich-text editor, which would store HTML in a plain field."""
    return forms.Textarea(attrs={**FORM_WIDGET_ATTRS, "rows": rows, "class": "form-control no-richtext"})


def _is_new(instance):
    return instance._state.adding


def _freeze(form, note):
    """Disable every field of a frozen record and say why."""
    for field in form.fields.values():
        field.disabled = True
    first = next(iter(form.fields.values()), None)
    if first is not None:
        first.help_text = note
    form.frozen_note = note


class FrozenFormMixin:
    """A frozen form never validates : the refusal is a message on the form."""

    frozen_note = None

    def clean(self):
        cleaned = super().clean()
        if self.frozen_note:
            raise ValidationError(self.frozen_note)
        return cleaned


def _linkable_pickers(form, names):
    """Offer the linkable targets plus those the record already holds."""
    instance = form.instance
    for name in names:
        field = form.fields.get(name)
        if field is None:
            continue
        linked = None
        if not _is_new(instance):
            model_field = instance._meta.get_field(name)
            if model_field.many_to_many:
                linked = getattr(instance, name).all()
            else:
                value = getattr(instance, f"{name}_id", None)
                linked = model_field.related_model._default_manager.filter(pk=value) if value else None
        field.queryset = linkable_or_linked(field.queryset, linked)


class TimeWindowsField(forms.CharField):
    """The windows of the impact grid, typed as ``4h, 24h, 72h, 1w, 1m``."""

    def prepare_value(self, value):
        if isinstance(value, (list, tuple)):
            return ", ".join(str(code) for code in value)
        return value

    def to_python(self, value):
        value = super().to_python(value)
        if isinstance(value, (list, tuple)):
            return list(value)
        return [part.strip() for part in (value or "").replace(";", ",").split(",") if part.strip()]

    def validate(self, value):
        super().validate(value)
        error = time_window_errors(value)
        if error:
            raise ValidationError(error)


# ── Business impact analysis ────────────────────────────────


class AnalysisForm(FrozenFormMixin, SteppedFormMixin, ScopedFormMixin, forms.ModelForm):
    """An analysis, edited while it is a draft (RG-BCM-04). Each step is a
    section, and a card of the page of the analysis."""

    time_windows = TimeWindowsField(
        label=_("Time windows"),
        widget=forms.TextInput(attrs=FORM_WIDGET_ATTRS),
        help_text=_("The durations of disruption the impacts are scored at, separated by commas : "
                    "h for hours, d for days, w for weeks, m for months, for example 4h, 24h, 72h, 1w, 1m."),
    )

    steps = [
        Step(_("Identity"), "clipboard-pulse", ["name", "owner", "scopes", "tags"], key="identity"),
        Step(_("Description"), "text-left", ["description"], key="description"),
        Step(
            _("Method"), "sliders", ["time_windows", "review_frequency_months"], key="method",
            intro=_("Each entry scores the impact of a disruption at each of these durations, from 1 (negligible) "
                    "to 4 (critical)."),
        ),
    ]

    class Meta:
        model = BusinessImpactAnalysis
        fields = ["name", "description", "owner", "time_windows", "review_frequency_months", "scopes", "tags"]
        widgets = {
            "name": forms.TextInput(attrs=FORM_WIDGET_ATTRS),
            "description": _textarea(5),
            "owner": forms.Select(attrs=SELECT_ATTRS),
            "review_frequency_months": forms.NumberInput(attrs={**FORM_WIDGET_ATTRS, "min": 1, "max": MAX_FREQUENCY_MONTHS}),
            "scopes": ScopeTreeWidget(),
            "tags": forms.SelectMultiple(attrs={**SELECT_ATTRS, "size": 4}),
        }
        help_texts = {
            "name": _('For example "Impact analysis 2026 : operations".'),
            "description": _("The method, who took part and the assumptions made."),
            "owner": _("The person who runs the analysis. They receive the reminder when it is due for review."),
            "review_frequency_months": _("Months between two reviews, from 1 to 36, counted from the validation."),
            "scopes": _("Validating the analysis supersedes the one validated before it for the same scopes."),
            "tags": _('Free words to find and group records, for example "ISO 22301".'),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        pick_among_active_people(self, ("owner",))
        if not _is_new(self.instance) and self.instance.workflow_state != BIA_DRAFT:
            _freeze(self, _("An analysis is edited while it is a draft : send it back to change it."))


class AnalysisCreateForm(CreationFormMixin, AnalysisForm):
    """Analysis creation : its name, who runs it and where it applies. The
    entries are added on its page, which lists what it still needs."""

    time_windows = None  # the default windows apply; they are changed on the page of the analysis
    steps = [Step(_("Identity"), "clipboard-pulse", ["name", "owner", "scopes"])]

    class Meta(AnalysisForm.Meta):
        fields = ["scopes", "name", "owner"]


def impact_field_name(category, index):
    return f"impact_{category}_{index}"


class BiaEntryForm(FrozenFormMixin, SteppedFormMixin, ScopedFormMixin, forms.ModelForm):
    """One entry of an analysis : its target, its objectives and its
    dependencies (RG-BCM-01, RG-BCM-03). Editable while the analysis is a
    draft (RG-BCM-04). The impact grid has its own form (``BiaImpactForm``)."""

    steps = [
        Step(_("Target"), "bullseye", ["activity", "essential_asset"], key="target",
             intro=_("Choose one activity or one essential asset.")),
        Step(_("Recovery objectives"), "stopwatch", [
            ["mtd_hours", "rto_hours", "rpo_hours"],
            "minimum_service_level",
            "peak_periods",
        ], key="objectives"),
        Step(_("Dependencies"), "diagram-3", ["support_assets", "suppliers", "sites"], key="dependencies"),
        Step(_("Notes"), "sticky", ["notes"], key="notes"),
    ]

    class Meta:
        model = BiaEntry
        fields = [
            "activity", "essential_asset", "mtd_hours", "rto_hours", "rpo_hours",
            "minimum_service_level", "peak_periods", "support_assets", "suppliers", "sites", "notes",
        ]
        widgets = {
            "activity": forms.Select(attrs=SELECT_ATTRS),
            "essential_asset": forms.Select(attrs=SELECT_ATTRS),
            "mtd_hours": forms.NumberInput(attrs=HOURS_ATTRS),
            "rto_hours": forms.NumberInput(attrs=HOURS_ATTRS),
            "rpo_hours": forms.NumberInput(attrs=HOURS_ATTRS),
            "minimum_service_level": _textarea(2),
            "peak_periods": _textarea(2),
            "support_assets": forms.SelectMultiple(attrs=MULTISELECT_ATTRS),
            "suppliers": forms.SelectMultiple(attrs=MULTISELECT_ATTRS),
            "sites": forms.SelectMultiple(attrs=MULTISELECT_ATTRS),
            "notes": _textarea(3),
        }
        help_texts = {
            "activity": _("Leave empty when the entry assesses an essential asset."),
            "essential_asset": _("Leave empty when the entry assesses an activity. Validating the analysis writes "
                                 "its figures on the essential asset."),
            "mtd_hours": _("How long the disruption can last before the harm is unacceptable, for example 24."),
            "rto_hours": _("How fast it must come back. It cannot exceed the maximum tolerable downtime."),
            "rpo_hours": _("How much data, counted in hours of work, may be lost, for example 4."),
            "minimum_service_level": _('What must still work during the disruption, for example "Emergency '
                                       'interventions only".'),
            "peak_periods": _('When a disruption hurts most, for example "Month-end closing".'),
            "support_assets": _("The systems, the premises or the teams it depends on."),
            "suppliers": _("For example the cloud host or the payment provider : a failure on their side stops it too."),
            "sites": _("Where it is carried out. A site lost means this entry is disrupted."),
            "notes": _("Anything the reviewer should know about the figures."),
        }

    def __init__(self, *args, analysis=None, **kwargs):
        super().__init__(*args, **kwargs)
        if analysis is not None and _is_new(self.instance):
            self.instance.analysis = analysis
        if analysis is None and self.instance.analysis_id:
            analysis = self.instance.analysis
        _linkable_pickers(self, ("activity", "essential_asset", "support_assets", "suppliers", "sites"))
        if analysis is not None and analysis.workflow_state != BIA_DRAFT:
            _freeze(self, _("The entries of an analysis are edited while it is a draft."))


class BiaEntryCreateForm(BiaEntryForm):
    """Entry creation : the target and its three figures, on one screen. The
    impact grid and the dependencies are filled from the analysis page."""

    steps = [
        Step(_("Target"), "bullseye", ["activity", "essential_asset", ["mtd_hours", "rto_hours", "rpo_hours"]]),
    ]

    class Meta(BiaEntryForm.Meta):
        fields = ["activity", "essential_asset", "mtd_hours", "rto_hours", "rpo_hours"]


def impact_field_name(category, index):
    return f"impact_{category}_{index}"


class _ImpactFields(forms.Form):
    """Builds one select per category and time window of the analysis."""

    def __init__(self, *args, entry=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.entry = entry
        windows = entry.analysis.window_labels
        scores = entry.scores()
        choices = [("", _("Not assessed")), *[(str(value), label) for value, label in ImpactScore.choices]]
        for category in ImpactCategory:
            for index, window in enumerate(windows):
                current = scores[category.value][index]
                self.fields[impact_field_name(category.value, index)] = forms.TypedChoiceField(
                    label=_("%(category)s at %(window)s") % {"category": category.label, "window": window},
                    choices=choices, coerce=int, empty_value=None, required=False,
                    initial=str(current) if current else "",
                    widget=forms.Select(attrs=SELECT_ATTRS),
                )


class BiaImpactForm(FrozenFormMixin, SteppedFormMixin, _ImpactFields):
    """RG-BCM-02 : the impact grid of an entry, one select per category and
    time window, scored 1 to 4, never decreasing as the disruption lasts."""

    def __init__(self, *args, entry=None, **kwargs):
        windows = entry.analysis.window_labels
        self.steps = [Step(
            _("Impacts"), "graph-up-arrow",
            [[impact_field_name(category.value, index) for index in range(len(windows))] for category in ImpactCategory],
            intro=_("Score the harm of a disruption that lasts each duration, from 1 (negligible) to 4 (critical). "
                    "A score never goes down as the disruption lasts."),
        )]
        super().__init__(*args, entry=entry, **kwargs)
        if entry.analysis.workflow_state != BIA_DRAFT:
            _freeze(self, _("The entries of an analysis are edited while it is a draft."))

    def impacts(self):
        windows = self.entry.analysis.window_labels
        result = {}
        for category in ImpactCategory:
            row = [self.cleaned_data.get(impact_field_name(category.value, i)) for i in range(len(windows))]
            if any(row):
                result[category.value] = row
        return result

    def clean(self):
        cleaned = super().clean()
        self.entry.impacts = self.impacts()
        error = self.entry.impacts_errors()
        if error:
            raise ValidationError(error)
        return cleaned


# ── Continuity plans ────────────────────────────────────────


class PlanForm(FrozenFormMixin, SteppedFormMixin, ScopedFormMixin, forms.ModelForm):
    """A plan, edited while it is a draft (RG-BCM-08) : an active plan is
    revised through its lifecycle, then approved again."""

    steps = [
        Step(_("Identity"), "life-preserver", [
            "name",
            ["plan_type", "owner"],
            "exercise_frequency_months",
            "scopes",
            "tags",
        ], key="identity"),
        Step(_("Strategy"), "signpost-2", ["strategy", "activation_criteria"], key="strategy"),
        Step(
            _("Coverage"), "diagram-3", ["activities", "essential_assets", "support_assets", "sites"], key="coverage",
            intro=_("What the plan brings back. Its recovery time is compared with the recovery time objectives of "
                    "the activities and essential assets it covers."),
        ),
        Step(_("Requirements"), "list-check", ["requirements"], key="requirements"),
        Step(_("Plan document"), "file-earmark-text", ["document"], key="document"),
    ]

    class Meta:
        model = ContinuityPlan
        fields = [
            "name", "plan_type", "owner", "strategy", "activation_criteria",
            "activities", "essential_assets", "support_assets", "sites", "requirements",
            "document", "exercise_frequency_months", "scopes", "tags",
        ]
        widgets = {
            "name": forms.TextInput(attrs=FORM_WIDGET_ATTRS),
            "plan_type": forms.Select(attrs=SELECT_ATTRS),
            "owner": forms.Select(attrs=SELECT_ATTRS),
            "strategy": _textarea(5),
            "activation_criteria": _textarea(3),
            "activities": forms.SelectMultiple(attrs=MULTISELECT_ATTRS),
            "essential_assets": forms.SelectMultiple(attrs=MULTISELECT_ATTRS),
            "support_assets": forms.SelectMultiple(attrs=MULTISELECT_ATTRS),
            "sites": forms.SelectMultiple(attrs=MULTISELECT_ATTRS),
            "requirements": forms.SelectMultiple(attrs=MULTISELECT_ATTRS),
            "document": forms.Select(attrs=SELECT_ATTRS),
            "exercise_frequency_months": forms.NumberInput(attrs={**FORM_WIDGET_ATTRS, "min": 1, "max": MAX_FREQUENCY_MONTHS}),
            "scopes": ScopeTreeWidget(),
            "tags": forms.SelectMultiple(attrs={**SELECT_ATTRS, "size": 4}),
        }
        help_texts = {
            "name": _('For example "Recovery of the main data centre".'),
            "plan_type": _("Business continuity keeps the activities going, disaster recovery brings the systems "
                           "back, crisis management steers the response."),
            "owner": _("The person accountable for the plan. They are told when it is activated and when an "
                       "exercise falls due."),
            "strategy": _('How the activities come back, for example "Fail over to the secondary site, then '
                          'restore from the nightly backups".'),
            "activation_criteria": _('When to activate the plan, for example "Main site unreachable for more '
                                     'than one hour".'),
            "activities": _("The activities the plan keeps going or brings back."),
            "essential_assets": _("The information and the processes the plan brings back."),
            "support_assets": _("The systems, the premises or the teams the plan restores."),
            "sites": _("For example the head office and the data centre : the plan applies when one of them is lost."),
            "requirements": _("The requirements the plan answers, for example ISO 27001 A.5.30."),
            "document": _("The approved document of the plan, from the documents module."),
            "exercise_frequency_months": _("Months between two exercises, from 1 to 36. The next exercise falls due "
                                           "this long after the last one validated."),
            "scopes": _("Users limited to certain scopes see only what is filed under theirs."),
            "tags": _('Free words to find and group records, for example "ISO 22301".'),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        pick_among_active_people(self, ("owner",))
        _linkable_pickers(
            self, ("activities", "essential_assets", "support_assets", "sites", "requirements", "document"),
        )
        if "requirements" in self.fields:
            self.fields["requirements"].queryset = self.fields["requirements"].queryset.select_related(
                "framework",
            ).order_by("framework__name", "requirement_number", "name")
        if not _is_new(self.instance) and self.instance.workflow_state != PLAN_DRAFT:
            _freeze(self, _("A plan is changed while it is a draft : revise it first."))


class PlanCreateForm(CreationFormMixin, PlanForm):
    """Plan creation : its name, its type, who owns it and where it applies.
    The strategy, the coverage and the steps are filled on its page."""

    decisions = ("plan_type",)
    steps = [Step(_("Identity"), "life-preserver", ["name", ["plan_type", "owner"], "scopes"])]

    class Meta(PlanForm.Meta):
        fields = ["scopes", "name", "plan_type", "owner"]


class RecoveryStepForm(FrozenFormMixin, SteppedFormMixin, ScopedFormMixin, forms.ModelForm):
    """One step of a plan (RG-BCM-07), editable while the plan is a draft."""

    steps = [Step(_("Recovery step"), "list-ol", ["title", ["owner_role", "target_minutes"], "description"])]

    class Meta:
        model = RecoveryStep
        fields = ["title", "owner_role", "target_minutes", "description"]
        widgets = {
            "title": forms.TextInput(attrs=FORM_WIDGET_ATTRS),
            "owner_role": forms.Select(attrs=SELECT_ATTRS),
            "target_minutes": forms.NumberInput(attrs={**FORM_WIDGET_ATTRS, "min": 0}),
            "description": _textarea(4),
        }
        help_texts = {
            "title": _('What is done, for example "Start the standby servers".'),
            "owner_role": _("The role that carries it out. The people assigned to it are told when the plan is "
                            "activated."),
            "target_minutes": _("When it must be done, counted from the activation, for example 120 for two hours."),
            "description": _("How it is done : the procedure, the tools, who to call."),
        }

    def __init__(self, *args, plan=None, **kwargs):
        super().__init__(*args, **kwargs)
        if plan is not None and _is_new(self.instance):
            self.instance.plan = plan
        _linkable_pickers(self, ("owner_role",))
        plan = plan or (self.instance.plan if not _is_new(self.instance) else None)
        if plan is not None and plan.workflow_state != PLAN_DRAFT:
            _freeze(self, _("The steps of a plan are changed while it is a draft : revise it first."))


# ── Exercises ───────────────────────────────────────────────


class ExerciseForm(FrozenFormMixin, SteppedFormMixin, ScopedFormMixin, forms.ModelForm):
    """An exercise, edited while it is planned (RG-BCM-12) : its results are
    recorded here, then frozen by *Record results*."""

    steps = [
        Step(_("Identity"), "activity", ["name", ["exercise_type", "scheduled_on"], "facilitator", "tags"],
             key="identity"),
        Step(_("Scenario"), "journal-text", ["scenario", "objectives", "participants"], key="scenario"),
        Step(
            _("Results"), "clipboard-data", [
                ["conducted_on", "achieved_recovery_minutes"],
                "outcome",
                "lessons_learned",
            ], key="results",
            intro=_("The date and the outcome are asked before the results are recorded, and the lessons learned "
                    "when the outcome is partial or a fail."),
        ),
    ]

    class Meta:
        model = ContinuityExercise
        fields = [
            "name", "exercise_type", "scheduled_on", "facilitator", "participants", "scenario", "objectives",
            "conducted_on", "achieved_recovery_minutes", "outcome", "lessons_learned", "tags",
        ]
        widgets = {
            "name": forms.TextInput(attrs=FORM_WIDGET_ATTRS),
            "exercise_type": forms.Select(attrs=SELECT_ATTRS),
            "scheduled_on": _date_widget(),
            "facilitator": forms.Select(attrs=SELECT_ATTRS),
            "participants": forms.SelectMultiple(attrs={**SELECT_ATTRS, "size": 6}),
            "scenario": _textarea(4),
            "objectives": _textarea(3),
            "conducted_on": _date_widget(),
            "achieved_recovery_minutes": forms.NumberInput(attrs={**FORM_WIDGET_ATTRS, "min": 0}),
            "outcome": forms.Select(attrs=SELECT_ATTRS),
            "lessons_learned": _textarea(4),
            "tags": forms.SelectMultiple(attrs={**SELECT_ATTRS, "size": 4}),
        }
        help_texts = {
            "name": _('For example "Failover of the data centre, spring 2026".'),
            "exercise_type": _("A tabletop talks the plan through, a technical recovery restores real systems, a "
                               "full interruption stops production."),
            "scheduled_on": _("The planned date. It appears in the calendar."),
            "facilitator": _("The person who runs the exercise."),
            "participants": _("The people who take part."),
            "scenario": _('The disruption played, for example "Fire in the server room at 9 a.m. on a Monday".'),
            "objectives": _("What the exercise must show, for example that billing restarts within 8 hours."),
            "conducted_on": _("The date it took place. It cannot be in the future."),
            "achieved_recovery_minutes": _("How long recovery took, in minutes. It is compared with the smallest "
                                           "recovery time objective the plan covers."),
            "outcome": _("Whether the plan worked : a success, partly, or a fail."),
            "lessons_learned": _("What did not work and what to change. It becomes the description of a finding "
                                 "raised from the exercise."),
            "tags": _('Free words to find and group records, for example "ISO 22301".'),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        pick_among_active_people(self, ("facilitator", "participants"))
        if "outcome" in self.fields:
            self.fields["outcome"].choices = [("", _("Not recorded yet")), *list(self.fields["outcome"].choices)[1:]]
        if not _is_new(self.instance) and self.instance.workflow_state != EXERCISE_PLANNED:
            _freeze(self, _("The results of a conducted exercise are frozen : send it back to change them."))


class ExerciseCreateForm(CreationFormMixin, ExerciseForm):
    """Exercise creation : the plan tested, what, how and when, on one screen."""

    owner_field = "facilitator"
    decisions = ("exercise_type",)
    steps = [Step(_("Identity"), "activity", ["plan", "name", ["exercise_type", "scheduled_on"], "facilitator"])]

    class Meta(ExerciseForm.Meta):
        fields = ["plan", "name", "exercise_type", "scheduled_on", "facilitator"]
        widgets = {**ExerciseForm.Meta.widgets, "plan": forms.Select(attrs=SELECT_ATTRS)}
        help_texts = {**ExerciseForm.Meta.help_texts, "plan": _("Only an active plan can be exercised.")}

    def __init__(self, *args, plan=None, **kwargs):
        super().__init__(*args, **kwargs)
        field = self.fields["plan"]
        field.queryset = field.queryset.filter(workflow_state=PLAN_ACTIVE).order_by("reference")
        if plan is not None:
            field.initial = plan.pk


# ── Activations ─────────────────────────────────────────────


class ActivationForm(SteppedFormMixin, ScopedFormMixin, forms.Form):
    """RG-BCM-16 : activate a plan, from its page or from an incident."""

    steps = [Step(_("Activation"), "exclamation-octagon", ["plan", "reason", "incident"])]

    plan = forms.ModelChoiceField(
        label=_("Continuity plan"), queryset=ContinuityPlan.objects.none(),
        widget=forms.Select(attrs=SELECT_ATTRS),
        help_text=_("Only an active plan that is not already activated is offered."),
    )
    reason = forms.CharField(
        label=_("Reason"), widget=_textarea(3),
        help_text=_('What happened, for example "Main data centre flooded at 6 a.m.". It opens the activation log.'),
    )
    incident = forms.ModelChoiceField(
        label=_("Incident"), queryset=None, required=False,
        widget=forms.Select(attrs=SELECT_ATTRS),
        help_text=_("The incident that calls for the plan, when there is one."),
    )

    def __init__(self, *args, plan=None, incident=None, **kwargs):
        from incidents.models import Incident

        self.base_fields["incident"].queryset = Incident.objects.order_by("-created_at")
        super().__init__(*args, **kwargs)
        free = ContinuityPlan.objects.filter(workflow_state=PLAN_ACTIVE).exclude(
            activations__workflow_state=ACTIVATION_ACTIVE,
        ).order_by("reference")
        self.fields["plan"].queryset = free
        if self.user is not None:
            from core.scoping import restrict_form_relations

            restrict_form_relations(self, self.user)
        if plan is not None:
            self.fields["plan"].initial = plan.pk
        if incident is not None:
            self.fields["incident"].initial = incident.pk


class LogEntryForm(SteppedFormMixin, forms.Form):
    """RG-BCM-17 : a line of the activation log, optionally a step reached."""

    steps = [Step(_("Log entry"), "journal-plus", ["text", "step"])]

    text = forms.CharField(
        label=_("Entry"), required=False, widget=_textarea(3),
        help_text=_('What happened, for example "Standby servers started, checks under way". Leave empty when '
                    "you only mark a step reached."),
    )
    step = forms.ModelChoiceField(
        label=_("Recovery step reached"), queryset=RecoveryStep.objects.none(), required=False,
        widget=forms.Select(attrs=SELECT_ATTRS),
        help_text=_("Its time is recorded and counts in the achieved recovery time."),
    )

    def __init__(self, *args, activation=None, **kwargs):
        super().__init__(*args, **kwargs)
        if activation is not None:
            reached = activation.log_entries.filter(kind=LogEntryKind.STEP_REACHED).values("step_id")
            self.fields["step"].queryset = activation.plan.steps.exclude(pk__in=reached).order_by("order")

    def clean(self):
        cleaned = super().clean()
        if not (cleaned.get("text") or "").strip() and not cleaned.get("step"):
            raise ValidationError(_("Write the entry or choose the step reached."))
        return cleaned


class RaiseFindingForm(SteppedFormMixin, forms.Form):
    """RG-BCM-15 : the finding raised from a partial or failed exercise."""

    steps = [Step(_("Finding"), "exclamation-diamond", ["finding_type", "recommendation"])]

    finding_type = forms.ChoiceField(
        label=_("Finding type"), widget=forms.Select(attrs=SELECT_ATTRS),
        help_text=_("A judgement on the gap : a major or minor nonconformity, or an observation."),
    )
    recommendation = forms.CharField(
        label=_("Recommendation"), required=False, widget=_textarea(4),
        help_text=_("What should be done to close the gap. The lessons learned become the description of the "
                    "finding."),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["finding_type"].choices = [(value.value, value.label) for value in RAISABLE_FINDING_TYPES]
        self.fields["finding_type"].initial = FindingType.MINOR_NON_CONFORMITY

