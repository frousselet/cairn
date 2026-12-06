# UI components

The component framework every Cairn screen is built from. A screen composes
these parts. It does not re-type card, `<dl>`, badge or form markup. If a screen
needs something the framework lacks, extend the framework (a tag in
`core/templatetags/ui.py`, its template in `templates/components/`, its CSS in
`static/css/cairn/10-framework.css`, a test in `core/tests/test_ui_framework.py`)
and then use it. Do not fork it into the page.

The [brand guidelines](../brand/brand-guidelines.md) are the visual source of
truth (palette, type scale, spacing, motion, accessibility). The
[interface conventions](ui-conventions.md) cover the rules a screen follows.
This page is the catalogue : what exists, how to call it, and which page anatomy
it belongs to. `/styleguide/` renders every component live in a running instance.

Everything here loads with `{% load ui %}`.

## Page anatomies

There are four kinds of screen. Each has one canonical anatomy.

### List page

```django
{% page_header _("Action plans") nav="compliance:action-plan-list" accent="compliance" %}
  <button class="btn btn-primary" hx-get="{% url '...-create' %}" hx-target="#drawer-form-content" hx-swap="innerHTML">
    <i class="bi bi-plus-lg me-1" aria-hidden="true"></i>{% trans "New action plan" %}
  </button>
{% endpage_header %}
<div class="list-layout">
  <div class="list-main">
    <div class="card">
      {% include "includes/list_toolbar.html" %}
      <div class="table-responsive"><table class="table table-hover mb-0">...</table></div>
    </div>
    {% include "includes/pagination.html" %}
  </div>
  <aside class="list-rail list-rail--kpi">{% include "includes/list_rail_kpis.html" %}</aside>
</div>
{% include "includes/list_filter_offcanvas.html" with filter_list_url=request.path %}
```

Reference : `compliance/templates/compliance/action_plan_list.html`. The table
itself follows the [table standard](../brand/table-standard.md). An empty
`<tbody>` renders [`{% list_empty %}`](#list_empty) : a register with nothing
in it says what the thing is and offers to create the first one, a register
emptied by a search says that instead.

A table that fits its card keeps a header that sticks under the page header. A
table wider than its card (many columns, a narrow screen) scrolls inside the
card instead, with a soft shadow on each edge that still hides columns : the
column freeze script in `base.html` toggles `.table-responsive--scroll`, there
is nothing to declare. `SortableListMixin` prefetches the `tags` of the listed
rows; any other relation printed on every row belongs in the view's
`get_queryset()` (`select_related` / `prefetch_related`), and
`core/tests/test_list_queries.py` shows how to prove a list costs the same
number of queries whatever its length.

### Detail page

```django
{% page_header obj.name reference=obj.reference nav="<list url name>" accent="<module>" %}
  {% include "includes/history_trigger.html" %}
  <a href="{% url '...-update' obj.pk %}" class="btn btn-primary" hx-get="{% url '...-update' obj.pk %}"
     hx-target="#drawer-form-content" hx-swap="innerHTML"><i class="bi bi-pencil me-1" aria-hidden="true"></i>{% trans "Edit" %}</a>
{% endpage_header %}
{% include "includes/history_panel.html" %}
{% include "includes/lifecycle_stepper.html" %}

{% detail_layout %}
  {% slot rail %}
    {% kpi_tile _("Lifecycle stage") obj.lifecycle_label icon="signpost-split" %}
    ... up to three more key figures ...
  {% endslot %}
  {% section_card _("Description") icon="text-left" %}...{% endsection_card %}
  ... one section_card per concern ...
  {% record_card obj %}
{% enddetail_layout %}
```

Reference : `compliance/templates/compliance/action_plan_detail.html`.

- **Header actions**, left to right : the history trigger, secondary actions
  (`btn-secondary`), **Delete** when the page offers it (`btn-danger` with the
  `trash` icon, opening its confirmation modal), then **Edit** as the single
  `btn-primary`, always last, always with the `pencil` icon and always opening
  the edit modal (`hx-get` into the drawer, with the page URL as `href` so a
  middle click still works).
- **The stepper** (the lifecycle bar) is the only place a state changes, and
  the only status display needed. Do not repeat the state as a badge in a card.
  It is one line : the path the record is on, the moves the user may make as
  buttons, and a toggle that opens the full graph. It needs no option and takes
  none : everything is derived from the registered lifecycle.
- **The rail** holds at most four `kpi_tile`. The first one is the lifecycle
  stage, then the figures a reader looks for first (priority, a due date, a
  count, a score).
- **The body** is a stack of `section_card`. Open with the description, or with
  an `overview` of the identifying facts, then the domain sections, then the
  relations, then comments. Always close with `record_card`.
- **No tabs**, unless the page really has separate modes (see the
  [conventions](ui-conventions.md)).
- **A record that is completed on its page** (the
  [usability standard](usability-standard.md)) opens its body with
  [`completeness_card`](#completeness_card) and gives each card the
  [`section_edit`](#section_edit) of the form section it shows. Reference :
  `context/templates/context/scope_detail.html`.

### Form

Every form opens in the modal shell. Its template is one line :

```django
{% extends "includes/modal_form.html" %}
{% block modal_title_icon %}<span class="drawer-title-icon"><i class="bi bi-list-check"></i></span>{% endblock %}
```

The fields, steps, helpers and progress come from the form
(`core.modal_forms.SteppedFormMixin`). The full-page version, used when the
`/edit/` URL is visited directly, is one line as well :

```django
{% extends "includes/page_form.html" %}
```

It renders the same fields in the same anatomy, every step shown as a titled
group, with the standard footer (Cancel on the left, the action on the right :
*Create* or *Save*). `core.mixins.HtmxFormMixin` provides its title
(`modal_title_create` / `modal_title_update`, or the title of the section the
form is opened on with `?section=<key>`), the name of its action, its
breadcrumb and its Cancel target. A creation is short and lands on the record
(`land_on_record = True`) : see the
[usability standard](usability-standard.md). A form with no `steps`
renders through `includes/form_fields.html` (non-field errors, the field loop,
the hidden fields), which is also what a non-stepped modal puts in its
`modal_form_fields` block.

The page holds a `page_form_lead` block between its header and the form,
outside it : the place of what carries forms of its own. A row of an EBIOS RM
workshop edited on its page puts its lifecycle bar there
(`{% include "includes/lifecycle_stepper.html" %}`, the view mixing in
`LifecycleStepperMixin`); in the side panel, whose whole content is the form
and itself a dialog, the row says the step it stands at and links to that page.

### Delete confirmation

```django
{% extends "includes/confirm_delete_modal.html" %}   {# drawer-served #}
{% extends "includes/confirm_delete_page.html" %}    {# direct visit #}
{% load i18n %}
{% block delete_title %}{% trans "Delete decision" %}{% endblock %}
{% block delete_message %}{% blocktrans with ref=object.reference %}Delete decision <strong>{{ ref }}</strong>?{% endblocktrans %}{% endblock %}
{% block delete_details %}<p class="text-muted small">{% trans "The 4 linked actions will become orphaned." %}</p>{% endblock %}
```

A drawer-served confirmation that can also be opened directly extends
`delete_shell` instead (`{% extends delete_shell|default:"includes/confirm_delete_modal.html" %}`)
and its view mixes in `core.mixins.ConfirmDeleteShellMixin`: the same blocks
then render in the modal from the drawer and as a full page on a direct visit.

`delete_button_attrs` adds attributes to the Delete button, for example
`disabled` while a protection rule forbids the deletion (say why in
`delete_details`).

Both shells name the object, state that the action cannot be undone, put Cancel
on the left and the red **Delete** on the right. Fill `delete_details` with the
consequences (linked records, protection rules). An inline delete button with
its own modal, in a table row for example, is `{% confirm_delete url=... name=... %}`.

## Catalogue

| Component | Kind | Use it for |
| --- | --- | --- |
| [`page_header`](#page_header) | block tag | The title bar of every page |
| [`detail_layout`](#detail_layout) | block tag + `rail` slot | The body of a detail page |
| [`kpi_tile`](#kpi_tile) | tag | One key figure in a list or detail rail |
| [`section_card`](#section_card) | block tag + `actions` / `footer` slots | A titled content card |
| [`subhead`](#subhead) | tag | A divider title inside a card |
| [`overview` / `ov_row`](#overview--ov_row) | block tags | Icon-led summary rows |
| [`meta_list` / `meta_item`](#meta_list--meta_item) | block tags | Label and value pairs |
| [`record_card`](#record_card) | tag | The traceability line that closes a detail page |
| [`completeness_card`](#completeness_card) | tag | What a record still needs, each line opening the dialog that fills it |
| [`section_edit`](#section_edit) | tag | The Edit button of a card : opens one section of the record's form |
| [`list_empty`](#list_empty) | tag | The empty row of a register |
| [`help_modal`](#help_modal) | tag (`help_tags`) | The help of a page : open until hidden, then a button that brings it back |
| [`definition_list`](#definition_list) | tag | Terms and what they mean (the glossary) |
| [`ref_link`](#ref_link) | tag | A linked element : reference pill and name |
| [`tag_list`](#tag_list) | tag | Tags as coloured pills |
| [`badge` / `choice_badge`](#badge--choice_badge) | tags | Status, level and result badges |
| `{% workflow_badge obj %}` | tag (`workflow_tags`) | The lifecycle state of an element |
| [`dash` / `or_dash`](#dash--or_dash) | tag / filter | The "no value" marker |
| `empty_state` | tag | An empty section (`compact=True` inside a card), with an optional action (`cta_url`, `cta_label`, `cta_modal=True` for a form opened in the dialog, `cta_icon`) |
| `iso_datetime` | filter | A timestamp stored as an ISO 8601 string (in a JSON snapshot), rendered like any other date-time |
| `plain_empty_option` | filter | A form field whose select opens on *Choose…* / *None*; applied by `includes/form_field.html` |
| `progress_bar` | tag | A percentage : a gauge and its value |
| [`gauge` / `stacked_gauge`](#gauge--stacked_gauge) | tags | A mineral gauge, whole or split into compliant / non-compliant / not assessed |
| [`pebble` / `rock` / `gauge_mask`](#pebble--rock--gauge_mask) | tags | The seeded outline of a pebble, a long pebble (`pill`), a cut stone or a gauge, as a CSS value |
| `confirm_delete` | tag | An inline delete button with its confirmation modal |
| `bulk_actions_bar`, `filter_chip`, `kpi_card`, `sidebar_card`, `illustration` | tags | See their docstrings in `core/templatetags/ui.py` |
| `sidebar_menu` | tag | The shell only (`base.html`) : the modules of the sidebar and their pages, from `core.navigation.MENU` |
| `.text-mono` | utility class | A machine value (reference, counter, dense date, shortcut) in Atkinson Hyperlegible Mono with tabular figures |
| [`back_url`](#back_url) | tag | A safe "back to where I came from" link |

### Slots

The block components take named **slots**. A slot is a region of the
component's markup that the caller fills, wherever it sits in the body :

```django
{% section_card _("Contacts") icon="person-lines-fill" %}
  {% slot actions %}<button class="btn btn-sm btn-secondary">...</button>{% endslot %}
  ...body...
{% endsection_card %}
```

A slot belongs to the component that directly contains it. Slots of a nested
component stay with that component.

### page_header

```django
{% page_header title reference=obj.reference nav="<list url name>" accent="<module>" subtitle=... icon=... compact=True %}
  ...action buttons...
{% endpage_header %}
```

`nav` builds the breadcrumb from the navigation (`MENU` in
`core/navigation.py`, which the module rail and the panel are rendered from as well) : section,
then entry, and on a detail page the reference as the last crumb. When the
entry has several views (the indicators, the dependencies), each of their list
pages also gets a row of links to the other views under its header, limited to
the views the reader may open. On detail pages the header also
shows who last changed the element, and when. `accent` takes a module key (see
the brand guidelines).

The title takes the free width and wraps inside it, so the actions always stay
on its right (they only drop under it on a phone). A title longer than 32
characters, which in practice means a record name rather than a section name,
renders one size down (`.page-header__title--long`) : the tag decides, a
template never sets a title size.

### detail_layout

```django
{% detail_layout rail_label=_("Key figures") %}
  {% slot rail %}...kpi_tile...{% endslot %}
  ...main column...
{% enddetail_layout %}
```

Below 1800 px the rail sits above the content, as a slim strip of key figures
(icon beside the label and value, two per line on a phone, where the icon is
dropped). From 1800 px it becomes a sticky right-hand column and the page widens. Without
a `rail` slot the main column takes the full width. The rail is an `<aside>`
named by `rail_label`.

### kpi_tile

```django
{% kpi_tile label value icon="calendar-check" tone="success" href=url suffix="%" size="lg" %}
```

`tone` is one of `accent` (default), `success`, `warning`, `danger`, `info` or
`neutral`. Semantic tones are reserved for figures that carry a status : use
`{{ value|badge_variant:"level" }}` to take the tone from the badge registry,
or `{{ pct|score_tone }}` for a compliance score (success from 80, warning from
50, danger below).
`size` is `lg` for a number and `sm` for a word or a date, and is inferred when
omitted. An empty value renders the dash. With `href`, the whole tile is a link.

### section_card

```django
{% section_card title icon="link-45deg" count=n id="relations" collapsible=True open=False flush=True hide_empty=True %}
  {% slot actions %}...{% endslot %}
  ...body...
  {% slot footer %}...{% endslot %}
{% endsection_card %}
```

The title is an uppercase eyebrow (`h2.section-card__title`), followed by an
optional `count` pill (zero is shown) and the `actions` slot on the right.

- `collapsible` turns the card into a native `<details>`, and `open=False`
  starts it folded. Its `actions` are rendered beside the `<summary>`, not
  inside it : a button inside the toggle is a control inside a control, which
  a keyboard and a screen reader cannot tell apart. They stay visible while the
  card is folded, so the Edit of a folded card opens its section without
  unfolding it first.
- `flush` drops the body padding, so a table runs edge to edge (its first and
  last cells keep the card's inset).
- `hide_empty` renders nothing when the body is empty, so an optional section
  needs no surrounding `{% if %}`.
- `clamp=True`, with an integer `count`, shows the first eight rows of the
  card's table (or of a list marked `data-clamp-items`) and a "Show all n"
  button under them. Use it for a list that can grow long on a page that is
  about something else : the requirements of a framework, the analyses of an
  assessment, the chronology of an incident. A link to a hidden row opens the
  card first. Below nine rows nothing changes.
- An `{% empty_state %}` inside a section card is always one line of small
  print under the title, whatever its options : an empty section never costs
  more height than a filled one.
- `classes` adds classes to the card (spacing outside a `detail_layout`).
- A card refreshed by HTMX keeps its `hx-*` attributes on a wrapping element
  (`<div id="..." hx-get=... hx-trigger=...>{% section_card %}...</div>`).

### subhead

```django
{% subhead _("Certified scope") icon="diagram-3" count=sites|length %}
```

A small uppercase divider for a second level inside a card, with an optional
`count` pill.

### overview / ov_row

```django
{% overview %}
  {% ov_row "journal-bookmark" _("Framework") %}<a href="..." class="ov-link">{{ obj.framework }}</a>{% endov_row %}
  {% ov_row "award" _("Certification body") %}{{ obj.issuer }}{% endov_row %}
  {% ov_row "text-left" _("Description") lead=True rich=True %}{{ obj.description|safe }}{% endov_row %}
{% endoverview %}
```

Each row shows only an icon and a value. The label is not displayed : it names
the row for assistive technology (`role="group"` + `aria-label`). A row whose
body renders empty is dropped, and an overview with no row renders nothing.
`lead` enlarges the row (use it for the description). `rich` styles rich-text
HTML.

### meta_list / meta_item

```django
{% meta_list cols=2 %}
  {% meta_item _("Start date") plan.start_date %}
  {% meta_item _("Supervisor") %}{% user_badge plan.owner size=28 link=True block=True %}{% endmeta_item %}
  {% meta_item _("Notes") wide=True %}...{% endmeta_item %}
{% endmeta_list %}
```

A `<dl>` grid with one, two or three columns (`cols`). It falls back to one
column on a phone. `meta_item` has two forms : the value inline (escaped), or a
block body. Either way an empty value renders the dash. `wide` spans every
column, and `hide_empty` drops an empty block item.

A list whose items are **all** empty reads as one line of small print naming
them (*Not filled in yet : Serial number, Hostname.*) in place of a grid of
dashes : a record created short opens on cards that say what can be filled in.
One value is enough to bring the grid back, with a dash where a value is
missing, so a field keeps its place from one record to the next.

### record_card

```django
{% record_card obj %}
```

The traceability of the record, as one line of small print closing the page :
reference, version, author, creation and last-change dates. It is on every
detail page, in the same place, and deliberately not a card of its own (it was
one, 270 px tall, on every page). A model that is not a `BaseModel` omits the
items it has no field for; a record with no known author shows the dash.

### completeness_card

```django
{% completeness_card completeness edit_url=edit_url %}
```

What the record still needs, as the first card of its page : the requirements
its lifecycle waits for (with the step they open), then the advised ones. A
line is the button that opens the dialog of the form section which fills it; a
requirement done elsewhere is a link to that page. Nothing is rendered for a
complete record, nor for a model that declares no `COMPLETENESS`
(`core/completeness.py`). `completeness` and `edit_url` come from
`core.mixins.CompleteOnRecordMixin` on the detail view; `edit_url` is empty for
a reader who may not edit, and the lines are then plain text.

A page made of rows passes no `edit_url` : the page of an EBIOS RM workshop
lists what the workshop needs before it is validated, and each line leads to
the card of the page where it is done (`href` of the requirement, to an anchor
such as `#feared-events`; the `{% section_card %}` takes the matching `id`).

### section_edit

```django
{% section_card _("Boundaries and exclusions") icon="bounding-box" %}
  {% slot actions %}{% section_edit edit_url "boundaries" _("Boundaries and exclusions") %}{% endslot %}
  ...
{% endsection_card %}
```

The Edit button of a card. It opens, in the dialog, the one section of the
record's form that the card shows (`Step(..., key="boundaries")`), instead of
walking the whole form. The third argument names the section for a screen
reader ("Edit : Boundaries and exclusions"). Renders nothing when `edit_url`
is empty. One card, one section : a card that mixes the fields of two sections
is two cards.

### list_empty

```django
{% for scope in scopes %}
  ...
{% empty %}
  {% url 'context:scope-create' as create_url %}
  {% list_empty title=_("No scope yet.") message=_("A scope says what your security work covers : ...") colspan=7 create_url=create_url create_label=_("New scope") permission="context.scope.create" %}
{% endfor %}
```

The empty row of a register. With nothing in the register it says what the
thing is (one sentence a newcomer understands, no acronym) and offers the
creation dialog to who holds `permission`. When the request carries a search or
a filter it reads *Nothing matches* instead, and offers nothing to create : the
record looked for may well exist.

### help_modal

```django
{% load help_tags %}
{% page_header _("Scopes") nav="context:scope-list" %}...{% endpage_header %}
{% help_modal "context.scope_list" %}
```

The help of a page, placed under its header : a title that names the page, a
text that says what the thing is in one sentence, gives an example and says
what to do first, and a link to the glossary. It is open until the reader hides it, and then
leaves a *Help on this page* button in its place, which brings it back; the
choice is kept per reader. The text comes from `helpers.HelpContent` (the
key, in the language of the reader) and is shipped by a data migration, never
written in the template : see [Words](../specs/governance/words.md) for the
rules a text follows. A page without a text renders nothing. The block is a
note named by its title, carries no inline style and no script (two actions
of `static/js/cairn/actions.js`).

### definition_list

```django
{% definition_list terms %}
```

A list of terms and what they mean, as a description list : the term on the
left, its definition on the right, stacked on a phone. Each entry is a mapping
with `term` and `definition`, and optionally `id` (an anchor, highlighted when
it is the target of the address), `lead` (what follows the term on its line :
the words of an acronym), `also` (the other names it is known by) and `url` /
`url_label` (where the thing lives). The glossary page is its only use so far.

### Long pages

Three mechanisms keep a detail page a page about its record. None needs a
declaration beyond what is shown here.

- **The section menu.** A page with six titled section cards or more gets a
  "Jump to a section" button at the head of its header actions, listing the
  cards with their counts. It is built in `base.html` from the cards the page
  renders; the header being pinned, it stays one click away while scrolling.
  A card it reaches stops clear of the pinned header at its measured height
  (`--page-header-height`, written by `base.html`), which a fixed offset got
  wrong on a phone, where the header wraps.
- **Clamped lists** : `clamp=True` on a section card, above.
- **Foldable table groups.** A table whose rows are grouped under header rows
  folds its groups : the header row carries `data-group-toggle="key"`
  (`tabindex="0" role="button" aria-expanded="true"`), its rows
  `data-group="key"`. Past fifteen rows the groups start folded, except the
  first header marked `data-group-pending` (the group with work left). What the
  reader opened is kept for the session under the `<tbody>`'s
  `data-group-store`, so an HTMX refresh of the body comes back as it was. A
  button with `data-group-toggle-all="#tbody-id"` unfolds or folds everything.
  Reference : `compliance/templates/compliance/assessment_results_table_body.html`.

A template comment longer than one line is written `{% comment %}...{% endcomment %}`.
`{# ... #}` only works on a single line : spread over several, its text is
printed in the page (a test enforces this).

### ref_link

```django
<div class="ref-links">
  {% for risk in plan.risks.all %}{% url 'risks:risk-detail' risk.pk as u %}{% ref_link risk url=u %}{% endfor %}
</div>
```

The element's reference pill, then its name as a link. `preview_url` opens the
element in the drawer instead of navigating. `label` overrides the name (it
defaults to `obj.name`, then `str(obj)`) and `reference` overrides the pill.
Stack several links in a `.ref-links` container.

### tag_list

```django
{% tag_list obj.tags.all %}            {# nothing when there is no tag #}
{% tag_list obj.tags.all dash=True %}  {# the dash when there is none #}
```

Each tag renders as a pill in its own colour. The label colour is chosen by
relative luminance, so a pale tag keeps a legible label. Only a `#rgb` or
`#rrggbb` value is ever written into the style attribute, and anything else
falls back to the neutral tone.

### colour_badge

```django
{% colour_badge level.color %}
```

A colour an administrator typed (the level of a risk scale, for instance),
shown as a badge of that colour. Only a `#rgb` / `#rrggbb` value reaches the
style attribute, anything else renders the dash, and the label takes the ink
that reads on the colour (`core.colors.label_on`) : a hand-written white label
fell under 2:1 on a pale green or a yellow.

### badge / choice_badge

```django
{% choice_badge plan "priority" %}                  {# tone from the registry, label from get_priority_display #}
{% choice_badge req "compliance_status" %}
{% choice_badge obj "state" type="status" %}
{% badge "critical" type="severity" %}              {# a raw value #}
{% badge variant="success" icon="check" label=_("Signed") %}
```

Every badge is a `.badge-dot` pill, in a table, a card or a header alike. Tones
come from `BADGE_REGISTRY` in `core/templatetags/ui.py` :

- `level` : priority, criticality, severity and impact share one ordinal scale.
- `finding` and `effectiveness` : audit findings, corrective action effectiveness and control effectiveness (with `not_tested`).
- `run_result` : the result of a control test run (`pass`, `partial`, `fail`).
- `tlp`, `notification_decision`, `triage_decision`, `response_action_status`, `timeline_entry_type`, `filing_outcome` : incident response.
- `issue_status` and `objective_status` : the context module's own status fields.
- `access_event` and `feedback_rating` : the access log and assistant feedback.
- `compliance` : requirement and assessment results.
- `treatment_decision`, `threat_zone` and `ebios_scale` (the EBIOS RM 1 to 4 scales).
- `methodology` and `dic` : categories, so they keep the identity colour.
- `status`, `approval` and `risk`.

`choice_badge` infers the type from the field name (see
`CHOICE_BADGE_TYPES`). Never write an `{% if value == '...' %}` chain to pick a
badge colour : add the value to the registry. A lifecycle state is
`{% workflow_badge obj %}`, which reads its tone from the lifecycle.

### rich

```django
<div class="ov-rich">{{ obj.description|rich }}</div>
```

Renders stored rich text (the pell editor's output) sanitized at render time :
only the editor's formatting tags survive, every attribute but a safe
`<a href>` is dropped, and scripts, styles, frames and forms are discarded.
Rich text reaches the database unfiltered through forms, the REST API and MCP,
so a user-authored field is **never** rendered with `|safe`. A value with no
markup (a transition comment folded into notes, a text written through the
REST API or MCP) is plain text : it is escaped and keeps its line breaks. JSON embedded in a
`<script>` element is built with `core.safe_json.dumps_for_script` (or
`json_script`), never `json.dumps` and `|safe`.

Every `textarea.form-control` is a rich-text editor, so any text field may hold
markup. A stored text is shown through `|rich`, or through `|striptags` for an
excerpt (a table cell, a tooltip); never raw and never through `|linebreaks`,
which print the tags. `core/tests/test_rich_text_rendering.py` reads every
template and fails on a text field shown any other way, with an explicit list
of exceptions (a CharField sharing a name, a text written in the code, the
plain-text page help) and the reason of each.

### gauge / stacked_gauge

```django
{% gauge objective.progress key=objective.pk tone="success" label=gauge_label %}
{% gauge 48 key="overall" size="lg" target=90 show_value=True %}
{% stacked_gauge compliant=12 non_compliant=3 not_assessed=5 key=framework.pk label=name %}
```

A mineral gauge (`docs/brand/brand-guidelines.md`, Mineral components) : one
bar masked by a smooth irregular outline drawn from `key`, so two gauges never
share a shape and a page renders the same shapes on every load. Give the key
of the record the gauge measures; without one, the gauge takes its rank on
the page. `tone` is `accent`, `success`, `warning` or `danger`; `target`
draws a tick; `label` is the accessible name (the value by default), since
the gauge is an image (`role="img"`). `stacked_gauge` splits the bar into
compliant, non-compliant and not assessed parts.

### pebble / rock / gauge_mask

```django
<span class="lc-step__mark" style="{% pebble 'lifecycle-step:'|add:step.value %}"></span>
<td style="{% rock cell.shape_key %}">...</td>
<span class="gauge" style="--gauge-mask:{% gauge_mask framework.pk %}">...</span>
```

The outline of an element whose markup is its own, as a CSS value :
`pebble` (a `border-radius` of eight radii between 36 and 64 %) for a badge,
a marker or an avatar; `rock` (eight radii between 6 and 17 px) for a cell of
a risk grid; `gauge_mask` (an inline SVG `mask-image`) for a gauge. All three
are computed in `core/minerals.py` from the key given. Never write a radius or
a mask by hand for these elements, and never give one to a button or a card.
`pill` (rounded ends of 8 to 15 px across and 40 to 60 % of the height) for
a badge, a reference, a tag or a key : a long element, which a pebble's
percentages would turn into a lens. Without a key, an element takes its rank
on the page. Python markup takes `pill_style()` from `core.templatetags.ui`.
An avatar is keyed on its person (`{% pebble user.pk %}`), so a person keeps
one outline across the pages; Python markup takes the same value from
`core.minerals.pebble(f"pebble:{user.pk}")`.

### dash / or_dash

```django
{{ obj.start_date|or_dash }}
{% dash %}
```

The single marker for an empty value. It is announced as "Not set" to screen
readers. Components that display values (`meta_item`, `kpi_tile`, `tag_list
dash=True`, `choice_badge`) apply it themselves.

### back_url

```django
<a href="{% back_url list_url %}" class="btn btn-secondary">{% trans "Back" %}</a>
```

Returns the referrer only when it comes from this host, otherwise the default.
Never write `request.META.HTTP_REFERER` into a template : it is set by the
client.

## Utilities

A short list of utility classes replaces the inline styles that recurred most :

| Class | Instead of |
| --- | --- |
| `.text-accent` | `style="color:var(--accent)"` |
| `.text-meta` | `style="color:var(--text-muted);font-size:.82rem"` (secondary information) |
| `.text-sm` | `style="font-size:.8rem / .85rem / .875rem"` (the 13 px step of the type scale) |
| `.link-inherit` | `style="color:inherit;text-decoration:none"` |
| `.cursor-pointer` | `style="cursor:pointer"` |
| `.sticky-rail` | `style="position:sticky;top:1rem;align-self:flex-start"` |
| `.min-w-0` | `style="min-width:0"` (lets a flex child truncate) |
| `.scroll-box` | a bounded list that scrolls (`max-height: 20rem`) |
| `.source-text` | a stored text shown exactly as a program receives it (the instructions of an agent skill) : verbatim, wrapped, bounded; give the `<pre>` `tabindex="0"` and an `aria-label` |
| `.tabular-nums` | numbers that must align |
| `.btn-icon` (`.btn-icon--danger`) | a calm icon-only button outside a table (always with an `aria-label`) |
| `.entity-logo` (`--sm`, `--lg`, `--fallback`) | a logo thumbnail with inline `width` / `height` / `object-fit` |

An inline `style` is acceptable only for a value computed per element (a width
percentage, a custom property such as `--tag-bg`). A fixed visual choice belongs
in a class.

## Stylesheets

The design system ships as ordered static files in `static/css/cairn/`. They are
linked by `templates/base.html` through `{% static_v %}` (cache-busted on change),
and the file order is the cascade :

| File | Holds |
| --- | --- |
| `00-tokens.css` | Design tokens : palette, semantic colours, dark theme, button fills, module accents |
| `01-base.css` | Element defaults and the typography ladder |
| `02-shell.css` | The sidebar (open and folded), the account and notification cards, main content area, vertical rhythm |
| `03-elements.css` | Bootstrap elements restyled : cards, tables, buttons, badges, tabs, alerts, forms, progress, pagination |
| `04-overlays.css` | Command palette and the assistant panel |
| `05-content.css` | Hero, references, table links, avatars, filters, TomSelect, rich text, modals |
| `06-responsive.css` | Mobile adjustments : the drawer and the top bar |
| `07-forms.css` | The modal form engine |
| `08-motion.css` | Page transitions, skeleton loader |
| `09-components.css` | Page header, empty state, KPI, list and detail layouts, lifecycle bar and graph |
| `10-framework.css` | The primitives on this page, the mineral components (gauges, risk grid) and the utilities |

Only rules that need the template engine stay inline in `base.html` : the
`@font-face` declarations of Atkinson Hyperlegible Next and Mono (`templates/includes/font_faces.html`, `{% static %}`) and the per-company accent override
(company settings).
