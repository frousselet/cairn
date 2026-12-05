# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
"""Web forms of module 9 (training).

**No form exposes a field the lifecycle or an act stamps** : ``launched_at``,
``closed_at`` and every enrolment stamp are written by ``transition_to()``,
``complete()``, ``self_attest()`` or ``excuse()``.

**A launched campaign renders frozen** : its audience was resolved at launch
(RG-TRN-05), so it opens with every field disabled and refuses to validate.
"""

from django import forms
from django.core.exceptions import ValidationError
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from context.widgets import ScopeTreeWidget
from core.lifecycle import linkable_or_linked, resolve_lifecycle
from core.modal_forms import CreationFormMixin, ScopedFormMixin, Step, SteppedFormMixin
from documents.forms import (
    CHECKBOX_ATTRS,
    FORM_WIDGET_ATTRS,
    MULTISELECT_ATTRS,
    SELECT_ATTRS,
    _active_users,
    _date_widget,
    _freeze,
    _is_new,
    _scoped,
    _textarea,
)

from .constants import IMPORT_MAX_BYTES
from .models import Competency, TrainingCampaign, TrainingCourse

TAGS_HELP = _('Free words to find and group records, for example "ISO 27001".')
SCOPES_HELP = _("Users limited to certain scopes see only what is filed under theirs.")


def _datetime_widget():
    return forms.DateTimeInput(attrs={**FORM_WIDGET_ATTRS, "type": "datetime-local"}, format="%Y-%m-%dT%H:%M")


def _linkable_m2m(form, names):
    """Only linkable records may be chosen; those already linked stay listed.
    Scope restriction is applied by ``ScopedFormMixin``."""
    instance = form.instance
    for name in names:
        if name not in form.fields:
            continue
        field = form.fields[name]
        linked = None if _is_new(instance) else getattr(instance, name).all()
        field.queryset = linkable_or_linked(field.queryset, linked)


# --- TrainingCourse ----------------------------------------------------------


class TrainingCourseForm(SteppedFormMixin, ScopedFormMixin, forms.ModelForm):
    """A course of the catalogue. Each step is a card of the page of the course."""

    steps = [
        Step(_("General information"), "mortarboard", [
            "title",
            ["course_type", "delivery"],
            ["duration_minutes", "owner"],
            "description",
            "scopes",
            "tags",
        ], key="general"),
        Step(_("Validity and assessment"), "patch-check", [
            ["validity_months", "pass_mark"],
            "allows_self_attestation",
            "attestation_statement",
        ], key="validity"),
        Step(_("Provider"), "building", [["provider", "provider_supplier"]], key="provider"),
        Step(_("Requirements and documents"), "diagram-3", ["requirements", "policies"], key="links"),
    ]

    class Meta:
        model = TrainingCourse
        fields = [
            "title", "course_type", "delivery", "duration_minutes", "owner", "description",
            "validity_months", "pass_mark", "allows_self_attestation", "attestation_statement",
            "provider", "provider_supplier", "requirements", "policies", "scopes", "tags",
        ]
        widgets = {
            "title": forms.TextInput(attrs=FORM_WIDGET_ATTRS),
            "course_type": forms.Select(attrs=SELECT_ATTRS),
            "delivery": forms.Select(attrs=SELECT_ATTRS),
            "duration_minutes": forms.NumberInput(attrs={**FORM_WIDGET_ATTRS, "min": 1, "max": 6000}),
            "owner": forms.Select(attrs=SELECT_ATTRS),
            "description": _textarea(4),
            "validity_months": forms.NumberInput(attrs={**FORM_WIDGET_ATTRS, "min": 1, "max": 60}),
            "pass_mark": forms.NumberInput(attrs={**FORM_WIDGET_ATTRS, "min": 0, "max": 100}),
            "allows_self_attestation": forms.CheckboxInput(attrs=CHECKBOX_ATTRS),
            "attestation_statement": _textarea(2),
            "provider": forms.TextInput(attrs=FORM_WIDGET_ATTRS),
            "provider_supplier": forms.Select(attrs=SELECT_ATTRS),
            "requirements": forms.SelectMultiple(attrs=MULTISELECT_ATTRS),
            "policies": forms.SelectMultiple(attrs=MULTISELECT_ATTRS),
            "scopes": ScopeTreeWidget(),
            "tags": forms.SelectMultiple(attrs={**SELECT_ATTRS, "size": 4}),
        }
        help_texts = {
            "title": _('For example "Annual security awareness" or "Secure development".'),
            "course_type": _("Awareness for everyone, technical for a trade, regulatory for an obligation such as "
                             "NIS2."),
            "delivery": _("How the course is followed : online, in a room, in a webinar, as a simulated attack."),
            "duration_minutes": _("The expected time to follow it, for example 45."),
            "owner": _("The person accountable for the course and its content."),
            "description": _("The objectives and the outline of the course."),
            "validity_months": _("How long a completion counts before it must be renewed, for example 12. Leave "
                                 "empty when it never expires."),
            "pass_mark": _("The score, out of 100, below which a recorded completion is a fail. Leave empty when the "
                           "course has no test."),
            "allows_self_attestation": _("Each person may declare the course completed themselves, by confirming "
                                         "the statement below."),
            "attestation_statement": _("The sentence each person confirms. {title} is replaced by the title of the "
                                       "course."),
            "provider": _('An internal team or a training company, for example "Security team".'),
            "provider_supplier": _("Choose it when a company of the supplier register delivers the course."),
            "requirements": _("The requirements this course answers, for example A.6.3 or NIS2 article 20.2."),
            "policies": _("The policies or charters the course teaches."),
            "scopes": SCOPES_HELP,
            "tags": TAGS_HELP,
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        instance = self.instance
        if "owner" in self.fields:
            self.fields["owner"].queryset = _active_users([instance.owner_id])
        if "provider_supplier" in self.fields:
            field = self.fields["provider_supplier"]
            current = field.queryset.filter(pk=instance.provider_supplier_id) if instance.provider_supplier_id else None
            field.queryset = linkable_or_linked(_scoped(field.queryset, self.user), current)
        _linkable_m2m(self, ("requirements", "policies"))


class TrainingCourseCreateForm(CreationFormMixin, TrainingCourseForm):
    """Course creation : what it is, how it is followed, how long it counts, on one screen."""

    decisions = ("course_type", "delivery")
    steps = [
        Step(_("General information"), "mortarboard", [
            "title", ["course_type", "delivery"], ["validity_months", "owner"], "scopes",
        ]),
    ]

    class Meta(TrainingCourseForm.Meta):
        fields = ["scopes", "title", "course_type", "delivery", "validity_months", "owner"]


# --- Competency --------------------------------------------------------------


class CompetencyForm(SteppedFormMixin, ScopedFormMixin, forms.ModelForm):
    steps = [
        Step(_("General information"), "award", ["name", "owner", "description", "scopes", "tags"], key="general"),
        Step(_("Required for"), "people", ["required_for_roles", "required_for_groups"], key="holders",
             intro=_("The competency is required for every active person assigned to these roles or member of "
                     "these groups.")),
        Step(_("Courses"), "mortarboard", ["satisfied_by"], key="courses",
             intro=_("Completing any of these courses satisfies the competency, for as long as the completion is "
                     "valid.")),
    ]

    class Meta:
        model = Competency
        fields = [
            "name", "owner", "description", "required_for_roles", "required_for_groups", "satisfied_by",
            "scopes", "tags",
        ]
        widgets = {
            "name": forms.TextInput(attrs=FORM_WIDGET_ATTRS),
            "owner": forms.Select(attrs=SELECT_ATTRS),
            "description": _textarea(4),
            "required_for_roles": forms.SelectMultiple(attrs=MULTISELECT_ATTRS),
            "required_for_groups": forms.SelectMultiple(attrs=MULTISELECT_ATTRS),
            "satisfied_by": forms.SelectMultiple(attrs=MULTISELECT_ATTRS),
            "scopes": ScopeTreeWidget(),
            "tags": forms.SelectMultiple(attrs={**SELECT_ATTRS, "size": 4}),
        }
        help_texts = {
            "name": _('For example "Annual security awareness" or "Incident handling".'),
            "owner": _("The person accountable for the competency. They are told when someone's competency "
                       "expires."),
            "description": _("What a competent person can do."),
            "required_for_roles": _("Every person assigned to these roles needs the competency."),
            "required_for_groups": _("Every member of these groups needs the competency."),
            "satisfied_by": _("Only an active course can be chosen."),
            "scopes": SCOPES_HELP,
            "tags": TAGS_HELP,
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if "owner" in self.fields:
            self.fields["owner"].queryset = _active_users([self.instance.owner_id])
        _linkable_m2m(self, ("required_for_roles", "satisfied_by"))


class CompetencyCreateForm(CreationFormMixin, CompetencyForm):
    """Competency creation : what it is, for whom, and which courses give it, on one screen."""

    steps = [
        Step(_("General information"), "award", [
            "name", "owner", ["required_for_roles", "required_for_groups"], "satisfied_by", "scopes",
        ]),
    ]

    class Meta(CompetencyForm.Meta):
        fields = ["scopes", "name", "owner", "required_for_roles", "required_for_groups", "satisfied_by"]


# --- TrainingCampaign --------------------------------------------------------


class TrainingCampaignForm(SteppedFormMixin, ScopedFormMixin, forms.ModelForm):
    """A campaign is edited in ``draft`` only : its audience is resolved at launch (RG-TRN-05)."""

    owner_field = None

    steps = [
        Step(_("Campaign"), "megaphone", ["name", ["course", "due_date"], "message", "scopes", "tags"],
             key="campaign"),
        Step(_("Session"), "calendar-event", [["session_date", "session_end"], "location", "trainer"],
             key="session"),
        Step(
            _("Audience"), "people", ["audience_users", "audience_groups", "audience_roles"], key="audience",
            intro=_("The audience is resolved once, at launch, into one enrolment per active person : a later "
                    "change to a group or a role does not change who was enrolled."),
        ),
    ]

    class Meta:
        model = TrainingCampaign
        fields = [
            "name", "course", "due_date", "message", "session_date", "session_end", "location", "trainer",
            "audience_users", "audience_groups", "audience_roles", "scopes", "tags",
        ]
        widgets = {
            "name": forms.TextInput(attrs=FORM_WIDGET_ATTRS),
            "course": forms.Select(attrs=SELECT_ATTRS),
            "due_date": _date_widget(),
            "message": _textarea(3),
            "session_date": _datetime_widget(),
            "session_end": _datetime_widget(),
            "location": forms.TextInput(attrs=FORM_WIDGET_ATTRS),
            "trainer": forms.Select(attrs=SELECT_ATTRS),
            "audience_users": forms.SelectMultiple(attrs={**SELECT_ATTRS, "size": 6}),
            "audience_groups": forms.SelectMultiple(attrs=MULTISELECT_ATTRS),
            "audience_roles": forms.SelectMultiple(attrs=MULTISELECT_ATTRS),
            "scopes": ScopeTreeWidget(),
            "tags": forms.SelectMultiple(attrs={**SELECT_ATTRS, "size": 4}),
        }
        help_texts = {
            "name": _('For example "Awareness 2026 : all staff".'),
            "course": _("Only an active course can be launched."),
            "due_date": _("The date by which each person completes the course. Reminders go out before and after "
                          "it."),
            "message": _("Shown to each person with the request."),
            "session_date": _("For a classroom or a webinar : when the session starts."),
            "session_end": _("Never before the start of the session."),
            "location": _("A room or a meeting link."),
            "trainer": _("The person who delivers the session and records the completions."),
            "audience_users": _("People enrolled by name, whatever their group or role."),
            "audience_groups": _("Every active member of the group at launch."),
            "audience_roles": _("Every person assigned to the role at launch."),
            "scopes": _("Leave empty to take the scopes of the course."),
            "tags": TAGS_HELP,
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        instance = self.instance
        if "course" in self.fields:
            field = self.fields["course"]
            current = TrainingCourse.objects.filter(pk=instance.course_id) if instance.course_id else None
            field.queryset = linkable_or_linked(_scoped(TrainingCourse.objects.all(), self.user), current).order_by(
                "reference",
            )
        if "trainer" in self.fields:
            self.fields["trainer"].queryset = _active_users([instance.trainer_id])
        if "audience_users" in self.fields:
            self.fields["audience_users"].queryset = _active_users(
                [] if _is_new(instance) else list(instance.audience_users.values_list("pk", flat=True))
            )
        _linkable_m2m(self, ("audience_roles",))
        if not _is_new(instance) and instance.workflow_state != resolve_lifecycle(TrainingCampaign).initial_step.code:
            _freeze(self, _("A launched campaign can no longer be edited : its audience was resolved at launch."))

    def clean(self):
        cleaned = super().clean()
        if getattr(self, "frozen_note", None):
            raise ValidationError(self.frozen_note)
        due = cleaned.get("due_date")
        if due and due < timezone.localdate():
            self.add_error("due_date", _("The due date is already past."))
        start, end = cleaned.get("session_date"), cleaned.get("session_end")
        if start and end and end < start:
            self.add_error("session_end", _("The session cannot end before it starts."))
        course = cleaned.get("course")
        if course is not None and not cleaned.get("scopes") and "scopes" in self.fields:
            # RG-TRN-18 : the campaign defaults to the course's scopes.
            cleaned["scopes"] = course.scopes.all()
        return cleaned


class TrainingCampaignCreateForm(CreationFormMixin, TrainingCampaignForm):
    """Campaign creation : which course, and by when, on one screen. The audience
    is chosen on the page of the campaign, which asks for it before the launch."""

    steps = [Step(_("Campaign"), "megaphone", ["name", ["course", "due_date"], "scopes"])]

    class Meta(TrainingCampaignForm.Meta):
        fields = ["scopes", "name", "course", "due_date"]


# --- Enrolments --------------------------------------------------------------


class ExcuseForm(SteppedFormMixin, forms.Form):
    """RG-TRN-07 : excuse a pending person, with a mandatory reason."""

    steps = [Step(_("Excuse"), "person-dash", ["reason"])]

    reason = forms.CharField(
        label=_("Reason"), widget=_textarea(4),
        help_text=_("e.g. left the organisation, long absence. The row keeps its history."),
    )


class ImportForm(SteppedFormMixin, forms.Form):
    """RG-TRN-12 : the CSV file of completions, read in a dry run first."""

    steps = [Step(_("Import completions"), "file-earmark-arrow-up", ["upload"])]

    upload = forms.FileField(
        label=_("CSV file"),
        widget=forms.ClearableFileInput(attrs={**FORM_WIDGET_ATTRS, "accept": ".csv,text/csv"}),
        help_text=_("Columns email and completed_on (YYYY-MM-DD), optionally score and result (completed or "
                    "failed). Nothing is recorded before you confirm."),
    )

    def clean_upload(self):
        upload = self.cleaned_data["upload"]
        if upload.size > IMPORT_MAX_BYTES:
            raise ValidationError(_("The file is larger than 2 MB."))
        return upload
