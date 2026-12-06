# Brand guidelines - Cairn

> Cairn is an open source GRC (Governance, Risk, Compliance) platform built
> for CISOs, DPOs, auditors and compliance officers. This document defines
> the visual system of the product. It is meant for developers shipping CSS
> classes as much as for designers iterating on screens.

---

## Table of contents

1. [About the name](#about-the-name)
2. [Logo](#logo)
3. [Colors](#colors)
4. [Typography](#typography)
5. [Spacing, radii, shadows](#spacing-radii-shadows)
6. [Iconography](#iconography)
7. [Components](#components)
8. [Mineral components](#mineral-components)
9. [Forms](#forms)
10. [Motion and transitions](#motion-and-transitions)
11. [Accessibility](#accessibility)
12. [Voice and tone](#voice-and-tone)
13. [Assets and files](#assets-and-files)

---

## About the name

**Cairn**, from Gaelic _càrn_: a deliberate stack of stones built to mark a
safe path through the mountains. Where the trail becomes uncertain, the
cairn reassures: someone has been here before you, you are on the right
path.

The metaphor fits compliance. A CISO facing NIS 2, a DPO facing GDPR, an
auditor facing ISO 27001 - all of them look for the cairns that mark an
otherwise complex path. Cairn (the product) is that marking.

**Positioning**

- Audit-grade: gravitas, rigour, traceability. No mascot, no marketing
  gradient, no superlative.
- Open source by choice: readable code, paid-down design debt, no
  proprietary magic.
- Bilingual by construction: every label is translatable; the name reads
  the same in French and English (`/kɛʁn/` ~ `/kɛərn/`).

**Pronunciation**

- FR: _kèrn_, like the typography term "kern".
- EN: _cairn_, single syllable, silent `i`.

---

## Logo

The Cairn logo is a **responsive two-variant system** : stones stacked on the
balise tile. Like a real cairn : up close, four stones laid one on the other,
each slightly off-balance; from far away, three upright stones whose
silhouette still reads.

**The tile** keeps the rounded square, its corners broken : each corner takes
a different radius and the sides bulge by a hair, as a stone cut by hand. The
stones are drawn at 76 % of the tile, so they keep a margin of their own.

### The two variants

| Variant | When | File |
| --- | --- | --- |
| **Primary** - Four stones | ≥ 24 px: brand of the sidebar, About dialog, sign-in, authorisation and error pages, high-res app icon | [`mark.svg`](./mark.svg) |
| **Small** - Three stones | ≤ 22 px: favicon, browser tab, low-res OS icon, dense lists | [`mark-sm.svg`](./mark-sm.svg) |

> Rule: under 24 px, switch to `mark-sm`. Above, stay on `mark`.
> 32 px belongs to the primary (where it starts to shine).

**Colours.** The tile is the identity balise blue `#2340A8`, and `#4A68D4` in
the dark theme for contrast on the night surface. The stones of the primary
mark are white at the base and lighten into blue toward the top (`#FFFFFF`,
`#E6ECFF`, `#C7D3FF`, `#A3B7FF` on the light tile; `#FFFFFF`, `#EEF2FF`,
`#D9E1FF`, `#C3D0FF` on the dark one); the small mark keeps three white
stones. On the account activation page the tile takes the company accent.

**In templates**, the mark is one include, never a pasted SVG :
`{% include "includes/cairn_mark.html" %}` renders the light and the dark
tile, switched by the theme; `{% include "includes/cairn_mark.html" with
tile="#2340A8" %}` renders one mark on the given tile, for a shell that does
not switch. The favicon of every page is `static/img/cairn_mark_sm.svg`.

### Wordmark

`CAIRN` in Atkinson Hyperlegible Next 800 at normal tracking, followed by a
small balise dot baseline-aligned - the silent signature of a validated stamp.

File: [`wordmark.svg`](./wordmark.svg).

### Lock-up

Mark on the left, wordmark on the right, gap between them: `1.5x` the
mark height.

```text
  ╭───╮
  │ ☰ │   CAIRN.
  ╰───╯
```

### Clear space

No graphic element shall enter a zone equivalent to **50% of the mark
height** around the logo. At a 32 px mark, that means 16 px of minimum
margin all around.

### Don'ts

- ❌ Do not reduce the primary variant under 24 px. Use `mark-sm` instead.
- ❌ Do not place the mark on a background that makes it unreadable (e.g.
  blue on blue). Prefer white, cream, or sufficiently contrasted ink.
- ❌ Do not invert the colours (the stones stay light on blue, never the
  other way around).
- ❌ Do not change the internal proportions, do not stretch, do not rotate
  the mark (the slight tilt of each stone is part of the drawing).
- ❌ Do not recolour the stones with a hue that would clash with the
  balise blue.
- ❌ Do not square the corners of the tile, nor round them evenly : the broken
  corners are part of the drawing.

---

## Colors

The **Ardoise** palette : a single identity colour (balise blue), slate
neutrals (a blue-tinted grey) for the surfaces and the text, and four semantic
colours **reserved for status only**. The ground of the application (the
sidebar and the page) is neutral : a very light grey in the light theme, a
very dark grey in the dark one. The white card on it keeps its border.

### Identity palette

| Token | Hex | Usage |
| --- | --- | --- |
| `--accent` | `#2340A8` | Balise blue, the colour of a trail mark. The identity colour, as a **fill** : logo, primary button, selection, completed step, progress. |
| `--accent-text` | `#2340A8` | Balise blue as **text** : links, accent labels, accent icons. Same value as the fill on the light theme, a lighter tint on the dark one (see Fill and ink). |
| `--accent-hover` | `#1A318A` | Deeper blue. `hover` / `active` state of primary. |
| `--accent-soft` | `#E4E9F7` | Pale blue. Active chip backgrounds, info alerts, the current page of a module, the halo of the current step. |
| `--accent-glow` | `rgba(35,64,168,.20)` | Soft halo around a focused field or a primary button. Decoration, never the only focus indicator. |
| `--accent-contrast` | `#FFFFFF` | What sits on the accent fill (button label, check mark). |

> Why blue and not an orange accent : in Cairn amber is a status (*to
> validate*, *partially compliant*). An amber identity colour would make every
> progress bar read as a warning.

### Neutrals : slate (surfaces and text)

| Token | Hex | Usage |
| --- | --- | --- |
| `--bg-app` | `#F8F8F8` | Ground of the application : the sidebar. |
| `--surface-panel` | `#F8F8F8` | Panels drawn on the ground. |
| `--bg-page` | `#F8F8F8` | The page. |
| `--surface-well` | `#EAEDF2` | A well : kanban column, inset zone, the current step of a lifecycle. |
| `--surface` / `--surface-raised` | `#FFFFFF` | Cards, modals, drawer, dropdowns, kanban cards, the current entry of the sidebar. |
| `--surface-muted` | `#F3F5F8` | Table row hover, secondary zone background. |
| `--surface-subtle` | `#DDE2EA` | Subtle fill : chips, counters, the empty part of a gauge, hovers on white. |
| `--text-primary` | `#161B26` | Titles, values, main table text. |
| `--text-secondary` | `#444C5C` | Secondary labels, meta information, the pages of a module. |
| `--text-muted` | `#576072` | Placeholders, eyebrows, counters, ancillary info. The lightest slate that carries text. |
| `--border-light` | `rgba(22,27,38,.14)` | Card, input, panel borders. |
| `--border-subtle` | `rgba(22,27,38,.06)` | Separators inside lists. |
| `--border-hairline` | `rgba(22,27,38,.04)` | Intra-table lines. |

The primitive scale (`--color-slate-0` to `--color-slate-900`) backs these
tokens; templates consume the semantic tokens.

### Semantic (status only)

| Token | Hex | Usage |
| --- | --- | --- |
| `--success` | `#2E9E5B` | Approved, compliant, complete. Badge, alert, status icon. |
| `--success-soft` | `#E5F3EA` | Success alert / chip background. |
| `--warning` | `#E08A1E` | Pending, to review, partially compliant. |
| `--warning-soft` | `#FCF0DF` | Warning alert / chip background. |
| `--danger` | `#D92D20` | Critical, non-compliant, expired, rejected, overdue. |
| `--danger-soft` | `#FBE9E7` | Danger alert / chip background. |
| `--info` | `#0891B2` | Neutral information. |
| `--info-soft` | `#E6F3F5` | Info alert / chip background. |

**Risk levels.** The cells of a risk matrix and of a risk grid take the
colour of their risk level, the one an administrator sets in the risk
criteria : the product adds no colour of its own. Their figures and labels
take the near-black or the white that reads at 4.5:1 or more on that colour
(`core.colors.label_on`), whatever it is. A level with no colour reads as not
assessed (`--hatch`, `#C0C7D3`, `#465061` dark), as the empty part of a
gauge does.

### Fill and ink

A colour has two tones, because a fill and a text do not need the same
contrast : a dot, a bar or an icon tile reads at 3:1, a word needs 4.5:1.

| Fill (dot, bar, tile, button) | Ink (text) | Light | Dark |
| --- | --- | --- | --- |
| `--accent` | `--accent-text` | `#2340A8` | `#A8BAF4` |
| `--success` | `--success-text` | `#17663A` | `#6FD39A` |
| `--warning` | `--warning-text` | `#8F4D07` | `#F2B565` |
| `--danger` | `--danger-text` | `#B42318` | `#F59A90` |
| `--info` | `--info-text` | `#0C6A82` | `#5CCBDF` |

> Rule: text never uses a fill token. `color: var(--success)` is a 3:1 colour
> used as a word; write `color: var(--success-text)`. A badge is the ink on
> the soft background (`--success-text` on `--success-soft`). A test fails
> the build on a fill token used as a text colour.

> Rule: no semantic colour is used as decoration. If an element is not a
> status, it takes balise blue or a neutral. The one sanctioned exception is an
> **action button**, where the semantic colour fills the button to signal
> the impact of the action itself (red = destructive, amber = caution,
> green = confirm, cyan = information) - see Buttons. Buttons are the only
> place a semantic colour appears as a solid fill.

### Dark mode (night slate)

Dark mode flips automatically via `[data-bs-theme="dark"]`. The rule: the
ground is a neutral very dark grey, never true black (#000), off-white text
never pure white. The surfaces on it keep the night slate and lighten toward
the front.

| Token | Hex |
| --- | --- |
| `--bg-app` / `--surface-panel` / `--bg-page` | `#131313` |
| `--surface-well` / `--surface-muted` | `#181E28` |
| `--surface` | `#1C222D` |
| `--surface-raised` | `#222936` |
| `--surface-subtle` | `#2A3240` |
| `--text-primary` | `#E4E8EF` |
| `--text-secondary` | `#B0B8C6` |
| `--text-muted` | `#98A1B1` |
| `--accent` | `#4A68D4` (the fill : buttons, markers) |
| `--accent-text` | `#A8BAF4` (the ink : the fill is too deep to read as text on the night surface) |

### WCAG 2.2 contrast

| Combination | Ratio | Compliance |
| --- | --- | --- |
| `text-primary #161B26` on `bg-page #F8F8F8` | 16.2:1 | AAA |
| `text-secondary #444C5C` on `surface #FFFFFF` | 8.6:1 | AAA |
| `text-muted #576072` on `surface #FFFFFF` | 6.3:1 | AA |
| `text-muted #576072` on `surface-well #EAEDF2` | 5.4:1 | AA |
| `text-muted #576072` on `surface-subtle #DDE2EA` | 4.9:1 | AA |
| `accent #2340A8` on `surface #FFFFFF` | 8.9:1 | AAA |
| `#FFFFFF` on `accent #2340A8` (primary button) | 8.9:1 | AAA |
| `success-text #17663A` on `success-soft #E5F3EA` (badge) | 6.1:1 | AA |
| `warning-text #8F4D07` on `warning-soft #FCF0DF` (badge) | 5.8:1 | AA |
| `danger-text #B42318` on `danger-soft #FBE9E7` (badge) | 5.6:1 | AA |
| `info-text #0C6A82` on `info-soft #E6F3F5` (badge) | 5.4:1 | AA |
| `success #2E9E5B` on `surface #FFFFFF` (fill only) | 3.4:1 | AA for a graphic, not for text |
| Label of a risk level on its colour (computed for each colour) | ≥ 4.5:1 | AA |
| Dark : `text-muted #98A1B1` on `surface-subtle #2A3240` | 5.0:1 | AA |
| Dark : `accent-text #A8BAF4` on `surface #1C222D` | 8.4:1 | AAA |
| Dark : `#FFFFFF` on `accent #4A68D4` | 5.0:1 | AA |

> Every text token reads at 4.5:1 or more on every surface (the ground, the
> page, a well, a card, a subtle fill), in both themes :
> `core/tests/test_contrast.py` recomputes the ratios from the tokens and
> fails the build otherwise. Slates lighter than `text-muted` (`slate-400`
> and below) are for borders and decoration, never for text. On a tinted
> table row the ancillary text takes `text-secondary`.

### Colours chosen by an administrator

The company accent and the Trust Center accent are free colours. Whatever is
typed, the interface derives from it (`core/colors.py`) : the **ink** (same
hue, lightness moved as far as 4.5:1 asks on each theme), the **label** that
sits on the fill (near-black or white, whichever reads), and for the Trust
Center banner a **fill** deepened until its white text reads. A pale yellow
stays a yellow button; the links drawn in it turn ochre.

---

## Typography

**Two faces of one family : Atkinson Hyperlegible Next for the interface,
Atkinson Hyperlegible Mono for machine values.** Atkinson Hyperlegible Next
carries the body, the UI, labels, controls, table content, titles and
emphasized values. It was drawn by Applied Design Works for the Braille
Institute to keep every letter distinct from its neighbours (`I`, `l` and
`1`; `O` and `0`), which suits a product read by auditors in dense tables.
Hierarchy comes from **weight and size, not a second display font**.

Atkinson Hyperlegible Mono, from the same family, is kept for what a machine
produces and a person quotes : **references** (`CAPL-6`), **counters** (the
count of a column, a badge on a section card), **dates in a dense layout** (a
kanban card, a preview), **percentages** and **keyboard shortcuts**
(`Ctrl K`). It never sets a sentence, a label or a title.

Both are licensed under **OFL-1.1** and **self-hosted** (not Google Fonts):
the variable `.woff2` files of the `@fontsource-variable` packages (Next
weights 200-800 in roman and italic, Mono weights 200-800), latin and
latin-ext subsets, are mirrored under `static/vendor/` by
`manage.py vendor_assets` and loaded through `@font-face`
(`templates/includes/font_faces.html`). No browser contacts a font CDN.

Exposed as tokens - never hardcode a family name in a component:

- `--font-sans` - Atkinson Hyperlegible Next stack (the default on `body`).
- `--font-display` - the same stack. The token is kept so a future accent
  face can be reintroduced in one place.
- `--font-mono` - Atkinson Hyperlegible Mono stack. Utility class
  `.text-mono` (mono face and tabular figures).

`font-synthesis: none` is set globally so any single-weight fallback renders at
its true weight (no synthesized faux-bold).

### Scale

Emphasis is carried by weight. The family stops at 800, the weight of every
title and emphasized value.

| Element | Family | Size | Weight | Tracking | Line-height |
| --- | --- | --- | --- | --- | --- |
| `h1` | Next | 1.75rem (28 px) | 700 | normal | 1.2 |
| `h2` | Next | 1.375rem (22 px) | 700 | normal | 1.25 |
| `h3` | Next | 1.125rem (18 px) | 600 | normal | 1.35 |
| `h4` | Next | 1rem (16 px) | 600 | normal | 1.4 |
| `h5` | Next | 0.9375rem (15 px) | 600 | normal | 1.4 |
| `h6` (eyebrow) | Next | 0.75rem (12 px) | 600 | +0.04em uppercase | 1.4 |
| `.display-4` / `.display-6` / `.text-display` | Next | 2.25rem (36 px) / … | 700 | normal | 1.1 |
| `.page-header__title` | Next | 2.25rem (1.625rem ≤992px · 1.25rem compact) | 800 | normal | 1.15 |
| `.page-header__title--long` (record names) | Next | 1.75rem (1.3125rem ≤992px) | 800 | normal | 1.2 |
| Section card title | Next | 1.1875rem (19 px) | 800 | normal | 1.3 |
| KPI / stat-card value · Overall compliance | Next | 1.375-2.8125rem | 800 | normal | 1-1.2 |
| `body` | Next | 0.9375rem (15 px) | 400 | normal | 1.6 |
| `.small` | Next | 0.8125rem (13 px) | 400 | normal | 1.6 |
| `.text-xs` | Next | 0.75rem (12 px) | 400 | normal | 1.6 |
| `.ref` (reference pill) | Mono | 0.75rem (12 px) | 500 | 0 | 1.4 |
| Counter, kanban date, shortcut | Mono | 0.6875-0.75rem | 400-600 | 0 | - |

### Rules

- **No UPPERCASE on titles.** Reserved for eyebrows (h6 and `.form-label`)
  as a discreet hierarchy cue.
- **No negative tracking.** Titles and KPI values use `letter-spacing: normal`;
  emphasis comes from weight (up to 800), never from tight tracking.
- **Wide tracking on eyebrows / uppercase only.** +0.04em to +0.08em on
  uppercase labels, badges and avatar initials - that's what creates the
  "small caps" effect. This is the only place positive tracking is allowed.
- **Tabular numbers everywhere** numbers align vertically (numeric table
  columns, KPIs). Utility class `.tabular-nums`.
- **Machine values in mono.** A reference, a counter, a dense date or a
  shortcut takes `--font-mono` (`.text-mono`); the mono face spaces its letters
  itself, so it takes no added tracking, even in uppercase.

### Choosing typefaces - the font matrix

If the type system is ever revisited, evaluate candidates with Google Fonts'
[font matrix](https://fonts.google.com/knowledge/choosing_type/pairing_typefaces_based_on_their_construction_using_the_font_matrix),
which describes a face in three layers and pairs on the first two:

- **Skeleton (form model)** - *Dynamic* (humanist, diagonal axis, open
  apertures, warm), *Rational* (vertical axis, closed apertures, orderly),
  or *Geometric* (compass-built, no axis, clean but impersonal).
- **Flesh** - contrast level (linear ↔ contrasting) and serif presence.
- **Skin** - fine details (serif shapes, terminals); ignored for pairing.

Pairing rules: (1) **same skeleton, different flesh** = harmonious;
(2) **diagonal across the matrix** (very different skeleton *and* flesh) =
deliberate, strong contrast; (3) **avoid different skeleton but same flesh**
(e.g. two sans of different construction) - it reads as dissonant.

Constraints for Cairn's body face: a Rational or Dynamic **linear sans**
(never Geometric for running UI text), variable, OFL, full Latin + accents,
good tabular figures. Atkinson Hyperlegible Next (a linear sans built on
distinct letterforms) satisfies all of these, which is why the product runs on
it; Atkinson Hyperlegible Mono, from the same family, shares its skeleton.

---

## Spacing, radii, shadows

### Radii

| Token | Value | Usage |
| --- | --- | --- |
| `--radius-xs` | 0.375rem (6 px) | Small pills. |
| `--radius-sm` | 0.5rem (8 px) | Tooltips. |
| `--radius-md` | 0.75rem (12 px) | Buttons, dropdowns, entries of the sidebar, kanban cards. |
| `--radius-lg` | 1.125rem (18 px) | Kanban columns, account and notification cards, drawer. |
| `--radius-card` | 1.25rem (20 px) | Cards. |
| `--radius-xl` | 1.375rem (22 px) | Hero, large-surface sections. |
| `--radius-2xl` | 1.5rem (24 px) | Dialogs. |

Cards and buttons are regular : the same radius on every corner. The organic
shapes are kept for the elements that carry data (see Mineral components).

### Shadows

Soft depth, never hard offset-block shadows. Hierarchy comes from shadows
AND spacing, not from thick borders. The light theme's shadows are tinted with
the slate ink (`rgba(22,27,38,…)`) rather than pure black.

| Token | Usage |
| --- | --- |
| `--shadow-xs` | Card at rest (very subtle). |
| `--shadow-sm` | Light raised element, kanban card, the current entry of the sidebar. |
| `--shadow-md` | Card on hover, stat-card hover, dropdown menu, button hover, modal / drawer surface. |
| `--shadow-lg` | Command palette cards, heavy floating panels. |
| `--shadow-xl` | Element floating above everything. |

### Spacing

The app uses Bootstrap classes (`mb-3`, `gap-2`, `g-4`, ...) with the
adjustments defined in the design system stylesheets (`static/css/cairn/`). In direct CSS, prefer `rem`
values consistent with the Bootstrap scale:

`0.25rem` / `0.5rem` / `0.75rem` / `1rem` / `1.25rem` / `1.5rem` / `2rem` / `2.5rem` / `3rem`

**Vertical rhythm.** One cadence for a page : `1.5rem` between blocks (cards,
the lifecycle bar, the key-figure strip, a banner) and `1rem` under the page
header. The page starts `1.75rem` from the top of the window. Calm does not
mean empty : on a laptop screen the first content block lands in the top third
of the page, and a list shows its first rows without scrolling. A component
that needs more air than this cadence is a component that is too big.

---

## Iconography

**[Bootstrap Icons](https://icons.getbootstrap.com/) 1.11.3** is the
single library. No FontAwesome, no Lucide, no mixing.

### Rules

- Always `<i class="bi bi-...">`, and always `aria-hidden="true"` when the
  icon is decorative (next to a text label).
- Default size in em (the icon follows the parent text size). Explicit
  size when the icon is isolated: 1rem for a button, 1.25rem for a header
  button, 1.5rem for an empty state.
- Colour via `color: currentColor` by default. Icons must never force an
  arbitrary colour.

### Recurring system icons

| Concept | Icon | Code |
| --- | --- | --- |
| Approved | check-circle | `bi-check-circle` |
| Pending | clock | `bi-clock` |
| Rejected | x-circle | `bi-x-circle` |
| Risk | exclamation-triangle | `bi-exclamation-triangle` |
| Essential asset | gem | `bi-gem` |
| Framework | journal-check | `bi-journal-check` |
| Search | search | `bi-search` |
| Plus / new | plus-lg | `bi-plus-lg` |
| Edit | pencil | `bi-pencil` |
| Delete | trash | `bi-trash` |

---

## Components

Shared primitives live in `core/templatetags/ui.py` and are documented
live on the `/styleguide` page (visit after login).

### Navigation : the sidebar

The shell has one column, declared once in `core.navigation.MENU` :

- **The sidebar** (`--sidebar-w`, 248 px, on `--bg-app`, a hairline from the
  page) : the brand and the fold button, the search (`Ctrl K`, on
  `--surface-muted`), the everyday entries (Dashboard, Calendar, Tasks), a
  separator, then one line per module, its Bootstrap icon, its name and a
  chevron, and at its foot the account and the notifications. Reference data
  and administration come last, after a second separator.
- **A module folds and unfolds its pages** : its line is a button; a click
  slides its pages open beneath it without leaving the page, and folds the
  module that was open (one at a time). The module holding the current page
  opens on every navigation and keeps its icon in `--accent-text`; nothing is
  stored per user. The pages sit on a guide line under the module's icon;
  the current page takes `--accent-soft` with `--accent-text` and an
  `--accent` pebble set on the guide line. A hover takes `--surface-muted`.
  Every line of the sidebar is a chip of stone : its own `{% rock %}` outline,
  which its hover and its selection take (the one exception to regular
  buttons, see Mineral components).
- **Folded** (`--sidebar-collapsed-w`, 84 px) : a rail of icons. An icon's
  name shows beside it on hover and on keyboard focus, and the icon carries it
  as its accessible name; the current module takes `--accent-soft`. A click
  on a module unfolds the sidebar on its pages. The button reads *Fold the
  menu* / *Unfold the menu*, and the device remembers the choice.
- **Account and notifications** open as cards beside the foot of the sidebar
  (`--surface-raised`, `--radius-lg`, `--shadow-lg`).
- **Phone and tablet** (under 992 px) : a top bar holds the brand, the search
  and the menu button (44 px targets); the menu opens the sidebar as a drawer,
  never folded.

### Kanban

- **Columns are wells** : `--surface-well`, radius `--radius-lg`, an inset
  hairline, the label in `--text-secondary` and the count in the mono face.
- **Cards are white** (`--surface`, radius `--radius-md`, `--shadow-sm`) :
  type and reference (mono) on top, the title on two lines at most, the status
  badge and the owner's initials, then the progress and the due date (mono).
- **Progress** is five segments of 20 %, filled in balise blue (the ink tint
  in the dark theme), shown only when the item keeps a completion percentage
  of its own.
- **Overdue** : a 3 px red edge on the card and the date in `--danger-text`
  with an icon, never colour alone.
- **Selection** : a first click selects a card (a 2 px blue ring) and shows its
  summary under the board : the deadline in mono digit tiles, the board's
  steps (completed in blue, current ringed on a well, ahead outlined), the
  status, the owner, the due date, the progress and *Open the record*. A
  second click opens the record. On a phone the summary is left out and a
  card opens at once.

### Cards

- `1px` border `--border-light`, radius `--radius-card` (20 px), no shadow by
  default. Regular corners.
- Clickable cards: add `.card--linked`. Hover lifts the card (-1px
  translateY + `--shadow-md`).
- Padding `1.375rem 1.5rem`. A section card's title is 19 px, weight 800, in
  `--text-primary`, never uppercase.

### Buttons

- Regular corners (`border-radius: var(--radius-md)`, 12 px), `1px` border,
  a minimum height of 44 px (36 px and a 10 px radius for `.btn-sm`, 32 px in
  a table row), weight 700, and a calm hover that lifts the shadow.
- **Solid fills, never outlines / wireframes.** Colour is carried by a
  solid fill, not by a border + text colour. The fill + label colour of
  each semantic variant is AA-tuned per theme through the `--btn-*-bg` /
  `--btn-*-fg` tokens.
- **Primary**: solid **balise blue** (`--accent`), white label. The main
  action of any screen.
- **Neutral / secondary**: white (`--surface`) with a `--border-light` line
  and the primary text. The single style for every non-semantic action
  (Cancel, Back, Export, filters).
- **Danger**: solid **red** (`--danger`). Destructive actions (delete).
- **Warning**: solid **amber** (`--warning`).
- **Success**: solid **green** (`--success`). Approve / confirm.
- **Info**: solid **cyan** (`--info`).
- **In tables**, action buttons stay calm: borderless, no fill until hover,
  and the icon keeps the variant's *colour* (not the solid white label),
  so rows read as quiet icon affordances rather than blocks of colour.
- `.btn-link` remains a plain inline text link.
- Bootstrap's `btn-outline-*` class names are remapped in CSS to the same
  solid fill as their `btn-*` counterpart, so existing markup keeps
  working: authors may use either name interchangeably, but **new markup
  should prefer the solid `btn-*` names**.

**Sizing & placement.** Default buttons (`.btn`) are the standard size;
use `.btn-sm` only for dense table rows and inline affordances. In modal
and confirmation footers, placement is standardized: the neutral
**Cancel** sits on the left (`me-auto`), the **primary / destructive**
action on the right. Cancel is always neutral (`btn-secondary`), never red.

### Page header

```django
{% page_header _("Risk register")
   eyebrow=_("Risks")
   icon="exclamation-triangle"
   accent="risks" %}
  <a href="..." class="btn btn-secondary">...</a>
  <a href="..." class="btn btn-primary">
    <i class="bi bi-plus-lg me-1" aria-hidden="true"></i>{% trans "New risk" %}
  </a>
{% endpage_header %}
```

- The title takes the free width and wraps inside it; the actions stay on its
  right and only drop under it on a phone.
- A record name (longer than 32 characters) renders one size down, so it holds
  on one or two lines. The tag decides; a template never sets a title size.
- Without `accent`: plain header, normal h1.
- With `accent="<module>"`: a 2 px coloured line appears under the eyebrow.
  Available modules: `risks`, `compliance`, `assets`, `context`, `reports`,
  `accounts`, `helpers`, `dashboard`.

### Form inputs (token-level)

Inputs use a `1px` border, radius `0.75rem`, padding `0.5625rem 0.875rem`.
Focus switches the border to `--accent-text` and adds a soft halo
(`0 0 0 3px var(--accent-glow)`); the border change is the indicator, the
halo is decoration. Labels are 13 px, weight 600, in
`--text-secondary`.

For the doctrine, anatomy, steps, validation, deletion, accessibility and
copy, see the dedicated [Forms](#forms) section below : it is the
operational reference when building any create, edit or delete modal.

### Tables

- Header transparent, weight 700, uppercase tracking `0.08em`,
  bottom border `1.5px subtle`.
- Row hover: `--surface-muted` (very light).
- Cell padding `0.75rem 1rem`.

### Badges, pills, refs

- `.badge-dot`: pill with a small coloured dot prefix. Semantics via
  Bootstrap classes (`text-bg-success`, etc.).
- `.ref`: Atkinson Hyperlegible Mono uppercase pill for reference codes (`RISK-001`).
  Background `--surface-muted`, border `--border-light`, no added tracking.

---

## Mineral components

A cairn is made of stones, none like another. The elements that carry data or
identity take an organic outline : the gauges, the cells of a risk grid and
the pebbles (a checkbox of the *To complete* list, a lifecycle marker, a
numbered step marker, a mark on a risk grid, every avatar of a person or a
supplier, the icon of a key figure, the logo of a framework, the mark of the
current page in the sidebar) and the long pebbles (every badge, reference,
tag, scope and keyboard key). Buttons and
cards stay regular, save the lines of the sidebar, each a chip of stone. Every progress bar is a gauge :
there is no Bootstrap `.progress` left in the interface.

### Rules

- **Every shape is unique.** No two elements share an outline. The shape is
  drawn from a fixed seed, the stable key of the element (the record, the cell
  coordinates, the module), so a page renders the same shapes on every load
  and in screenshots (`core/minerals.py`).
- **Every shape is rounded.** No corner, no flat facet, no slanted cut.
- **The irregularity is barely perceptible.** A mineral element reads as a
  gauge, a cell or a badge first; nothing reads as a cartoon.
- **An element without a key takes its rank on the page** (every template of
  the response counts on, `MineralPageMiddleware`), so two badges of one page
  never share an outline and a page still renders the same on every load.
- **A shape is decoration.** Every element keeps its value as text or as an
  accessible name; the shape never carries meaning alone.

### Gauges

One continuous bar, 10 px high (14 px for the overall compliance), masked by
a smooth irregular outline : a stratum of rock (`mask-image` of an inline SVG,
allowed by the Content Security Policy as a `data:` image). The fill ends
round and carries a light sheen; the empty part takes `--surface-subtle`. A
target is a 2 px tick in the primary ink across the bar. A gauge split into
compliant, non-compliant and not assessed parts joins them with 2 px gaps.
Templates use `{% gauge %}`, `{% stacked_gauge %}` or `{% gauge_mask %}`
(`docs/sdk/ui-components.md`). A bar that a script fills (the meter of a
form, the installation progress) is a `.gauge` with its `{% gauge_mask %}`.

### Risk grid

The cells are cut stones : squares whose eight radii are drawn between 6 and
17 px (`{% rock %}`), filled with the colour of their risk level (see Colors),
their figure in the label computed for it. The page of a risk places its evaluations on the grid as
pebbles numbered in the order of time (1 initial, 2 current, 3 residual), the
current one filled, the residual one dashed, and a dashed line goes from the
current to the residual cell.

### Pebbles

Eight elliptical radii between 36 and 64 % (`{% pebble %}`), so no side is
ever flat : the marks of the lifecycle bar (a completed step is filled with
`--accent` and a check), the marks of the *To complete* list (outlined in
`--text-muted`, `--warning` for a blocking item), the marks of a risk grid
and the avatar of the sidebar.

---

## Forms

Forms are where audit-grade rigour meets day-to-day data entry. Every
field reads like a contractual statement: the label is precise, the
helper removes ambiguity, the error tells the user what to fix. Forms
default to server-side validation and always preserve the user's input on
error.

### Principles

These eight rules govern **every** form in the product. They are not
suggestions to weigh case by case : a screen that breaks one of them is a
bug, not a variant. The aim is the 2026 baseline for data-entry surfaces -
focused, single-task overlays that never make the user lose their place,
never make them scroll to find the next field, and always tell them how
far they have left to go. A form must be usable by someone who has never
seen the product : the measurable part of these rules is the
[usability standard](../sdk/usability-standard.md), held by tests.

| # | Principle | What it means concretely |
| --- | --- | --- |
| 1 | **One model, everywhere** | All forms share the same shell, the same field anatomy, the same footer, the same motion. A user who has filled one form knows how every other form behaves. |
| 2 | **Overlay, never a new page** | A form opens as a modal layered above the dimmed current interface. It never navigates away. Closing it returns the user to the exact context (scroll position, filters, selection) they left. |
| 3 | **Reusable by construction** | The shell, the field partials and the step chrome are shared components. A new form composes them; it never re-implements layout, validation rendering or footer. |
| 4 | **One form per action** | Create and edit are distinct forms - distinct form classes, distinct endpoints, distinct modals, distinct titles. No single template branches on `instance.pk` to do both jobs. |
| 5 | **No vertical scroll, visible progress** | Every step fits within the viewport on a 13-inch laptop. A form too large for one step becomes a multi-step modal, and the user always sees where they are and what remains. |
| 6 | **Required fields are unmistakable** | Required fields are marked at the label and counted in the progress meter. The user never discovers a field was mandatory only after submitting, and a field left empty answers with its own name. |
| 7 | **A helper says something, or is absent** | A helper tells what the label does not : an example, a consequence, how to answer. It is always visible under the control, never hidden behind a tooltip or an info icon. A helper that says its label again ("Name : name of the scope") is removed : it costs a line and teaches the reader to skip helpers. |
| 8 | **Create short, complete on the record** | A creation asks for what makes the record exist : six fields at most, one screen, no steps. The record then opens on its own page, which lists what it still needs and edits it one card at a time. Its lifecycle refuses to make it authoritative while something it needs is missing. |

### One model, everywhere : the form modal

There is a single form surface : a **modal layered over a scrim** that
dims the current interface. It is HTMX-driven, opened from a list row, a
detail page or a header action, and it is the canonical shell for create,
edit and confirm alike.

- The form **never navigates**. The URL behind it does not change to a
  full-page form route; the underlying screen stays mounted and dimmed.
  One exception, on purpose : a **creation closes on the page of the new
  record**, where the rest of it is filled in (principle 8).
- Closing (Escape, scrim click, Cancel) **restores the exact context** :
  scroll position, applied filters, table selection. The user resumes
  where they were, not on a reloaded list.
- Width follows content : a single-column modal for compact forms, a
  wider multi-step modal for rich objects. Never a two-column metadata
  sidebar - that pattern belonged to the page forms this doctrine
  replaces.
- The scrim is **identical to the command palette / search overlay** : a
  page-tinted translucent veil (`color-mix(--bg-page 82%, transparent)`)
  with a soft `blur(4px)`, never a dark dim. The modal surface itself
  carries the **same hairline border and soft frosted shadow as the
  buttons** (`1px var(--border-light)`, `--shadow-md`), so it reads as a
  member of the same glass family. It enters with `.fw-pop` (honouring
  `prefers-reduced-motion`).

Canonical shell : [`templates/includes/modal_form.html`](../../templates/includes/modal_form.html).
Build every form by extending it and filling its field block. Do not
author bespoke form pages.

> Migration note : the previous single-column / two-column **page form**
> patterns and the standalone delete **page** are retired. Existing page
> forms (e.g. `risk_form.html`, `issue_form.html`) move into the modal
> shell as create / edit modals; their content is unchanged, only the
> container is.

### Reusable by construction

A form is assembled from shared parts, never hand-built :

- **Shell** : `modal_form.html` provides the scrim, the header (title +
  close), the step chrome, the body region and the sticky footer.
- **Field** : a single field partial renders label, control, helper and
  error in the fixed [anatomy](#anatomy-of-a-field) order. Templates
  iterate fields through it; they do not lay out `<label>` / control by
  hand.
- **Footer** : the action cluster (primary + cancel) is one include with
  fixed order and styling.

If a form needs a layout the shared parts do not offer, extend the shared
part - do not fork it into the template.

#### Engine (implementation)

The single source of truth is the form. A form mixes in
`core.modal_forms.SteppedFormMixin` and declares `steps`; everything else
is derived.

| Piece | Where | Role |
| --- | --- | --- |
| `SteppedFormMixin` / `Step` | `core/modal_forms.py` | Declarative steps, row layout, coverage + row-cap validation, `is_stepped` / `is_multistep` / `modal_size` / `required_field_count` / `iter_steps()`. A step with a `key` is a section (`FormClass(..., section="key")`), with an optional `intro`; required errors are named after their field. |
| `HtmxFormMixin` | `core/mixins.py` | Serves the form in the modal or on a page, opens it on `?section=<key>`, names the action (*Create* / *Save*), lands on the record after a creation (`land_on_record`). |
| `Completeness` | `core/completeness.py` | What a record needs before its lifecycle lets it through; `{% completeness_card %}` lists it on the record page. |
| Shell | `templates/includes/modal_form.html` | Modal chrome; emits `data-mform`, `data-modal-size`, `novalidate` (multi-step) and the progress / footer. |
| Field / row / progress | `includes/form_field.html`, `form_row.html`, `form_steps.html`, `form_progress.html` | Auto-render of the steps. |
| Generic JS + CSS | `templates/base.html` (JS), `static/css/cairn/07-forms.css` (CSS) | Step navigation, completion meter, dialog sizing, focus, widget re-init, `#hx-live` error count. No per-entity JS. |
| Container | `#itemDrawer` (in `base.html`) | One centered Bootstrap modal, swap region `#drawer-form-content`, driven by the shared `HtmxFormMixin` (`core/mixins.py`). |
| Custom field widgets | `context/widgets.py` | `IconPickerWidget`, `ImageUploadWidget` - reusable controls that auto-render in a step. |

Rules the engine enforces at instantiation: every visible field appears
in exactly one step; a step holds at most `max_rows_per_step` (default 7)
layout rows. `modal_size` is `md` single-step, `lg` multi-step.

A new entity form is therefore: a `XBaseForm(SteppedFormMixin, …)` with
`steps` + per-field `help_texts`, thin `XCreateForm` / `XUpdateForm`
subclasses, two view `form_class` lines + modal titles, and a template
reduced to the header icon. Nothing else.

### One form per action

Create and edit are **separate forms**, not one template toggled by a
conditional.

- Distinct form classes (`RiskCreateForm`, `RiskUpdateForm`) and distinct
  endpoints / modals. Each can carry the field set, defaults and helpers
  that its action actually needs.
- Create starts empty, focuses the first field, and may hide audit fields
  that only exist after a first save (approval, history).
- Edit pre-fills from the instance, keeps audit-relevant fields visible
  (readonly where appropriate, never silently stripped), and never
  repeats the stored value in a placeholder or helper.
- Titles state the action and the object : **New risk** / **Edit risk**,
  never "Risk form" or "Create".

This costs a little duplication and buys clarity : each form does exactly
one job, and neither carries dead branches for the other.

### No vertical scroll, visible progress

A form must never make the user scroll to reach a field or the submit
button. Two mechanisms keep this true :

**Fit, or split.** A form whose fields fit one viewport is a single-step
modal. A form with more fields becomes a **multi-step modal** : fields are
grouped by meaning (see [Field grouping](#field-grouping)) into steps,
each step short enough to fit without scrolling. Never let a single step
overflow - add a step instead.

**Always show progress.** The user always knows where they are and what
remains :

- **Multi-step** : a step indicator sits in the modal header - numbered,
  labelled pills connected by a thin rule, with done / current / upcoming
  states (the same visual language as the workflow stepper). The current
  step is the blue pill; upcoming steps are faded. Each step is a **button** :
  a step already filled in reopens, and every step of a record being edited.
  Creating, forward is gated on the current step's required fields being
  valid; backward is always free and never loses input. Editing, nothing is
  gated : the record exists, the server validates on save.
- **Single-step** : a slim **completion meter** in the header counts
  required fields - "2 of 5 required" - filling toward blue as the user
  progresses. It is a calm progress signal, not a validation alarm :
  neutral until submit.

| Need | Mechanism | Treatment |
| --- | --- | --- |
| Form fits one viewport | Completion meter | Header chip "N of M required", `--accent` fill, `--surface-subtle` track. |
| Form exceeds one viewport | Step indicator | Header stepper, pills blue / check / faded, thin connecting rule. |

**Every form ends on a footer whose buttons carry words.** A multi-step
form has the same footer as any other, with two more buttons : **Cancel**
on the left; **Previous** (from the second step on), **Next** and the
action on the right. Creating, the action (**Create**) comes on the last
step, in place of Next. Editing, the action (**Save**) is offered on every
step and Next becomes the quiet button : one primary action at a time. No
button made of an icon alone moves through a form : the round arrows that
once floated outside the dialog told a newcomer neither what they did nor
that the left one was the way back. On a phone the buttons wrap, and the
action of a record being edited takes the last row whole.

When the active step changes, the modal **morphs its height with a smooth
260 ms ease** (a measure-swap-measure height tween on the modal content)
instead of snapping, so steps of different heights feel continuous.
`prefers-reduced-motion` skips the tween.

### Anatomy of a field

The four parts of any field, always in this order: label, control,
helper, error. The helper is there **when it says something the label does
not** : an example ("Head office", "The whole company"), a consequence
("They get access to everything in it"), how to answer ("Write *no
exclusion* when it covers everything"). A field whose label says it all
carries none. A notion that needs explaining is explained once, in the
sentence that introduces its step (`Step(..., intro=...)`), not under each
of its fields.

```django
<div class="mb-3">
  <label for="{{ field.id_for_label }}" class="form-label">
    {{ field.label }}{% if field.field.required %} *{% endif %}
  </label>
  {{ field }}
  <div class="form-text">{{ field.help_text }}</div>
  {% for error in field.errors %}<div class="invalid-feedback d-block">{{ error }}</div>{% endfor %}
</div>
```

| Slot | Class | Spec |
| --- | --- | --- |
| Label | `.form-label` | 13 px / 600 / `--text-secondary`. Trailing `*` on required (with a space before it). Never hidden, never replaced by a placeholder. |
| Control | `.form-control` / `.form-select` / `.form-check-input` | 15 px / 500 / `--text-primary`. 1 px border, radius `0.75rem`, padding `.5625rem .875rem`. |
| Helper | `.form-text` | 13 px / 400 / `--text-muted`. **Present when it adds to the label, absent otherwise.** Short, concrete : an example, a consequence, how to answer. No terminal punctuation unless it's a full sentence. |
| Error | `.invalid-feedback.d-block` | 13 px / 400 / `--danger`. Says what to fix, not just "invalid". A required field left empty names itself and the act : *Fill in "Name".*, *Choose a value for "Type".* (set by the engine, a form may give its own). Use `.d-block` so it appears unconditionally below the control. |

**An empty select says what empty means.** A select never opens on Django's
row of dashes : a required one opens on *Choose…*, an optional one on *None*.
The shared field partial does it (`{{ field|plain_empty_option }}`), so a field
rendered by hand applies the same filter.

**When the labels do not all fit, the step indicator names one step.** On a
phone, or in a form of more than four steps, the step being filled in shows
its label whole; the others keep their number (their name stays in the
tooltip and in the accessibility tree). Labels cut to their first letters
name nothing.

### Visual states

| State | Treatment |
| --- | --- |
| Default | Border `--border-light`, surface background. |
| Hover | Border darkens to `rgba(22,19,18,.22)` (subtle, not aggressive). |
| Focus | Border `--accent-text`, soft halo `0 0 0 3px var(--accent-glow)`. |
| Filled | No special styling: a value is its own signal. |
| Placeholder | `--text-muted` at full opacity, weight 400 (told from a typed value by its tone and weight; a fainter one drops under 4.5:1). |
| Disabled / readonly | Background `--surface-muted`, text `--text-secondary`. |
| Invalid | Add Bootstrap `.is-invalid` (red border). Error appears below as `.invalid-feedback.d-block`. |

### Layout inside the modal

Everything lives in one column, inside the modal body. There is no
metadata sidebar and no full-width page grid : those belonged to the
retired page forms.

#### Single step

For a form that fits one viewport : iterate fields through the field
partial in a single column, show the completion meter in the header, and
end with the sticky footer. This is the default.

```django
{% extends "includes/modal_form.html" %}
{% block modal_form_title %}{% trans "New risk" %}{% endblock %}
{% block modal_form_fields %}
  {% for field in form %}{% include "includes/form_field.html" %}{% endfor %}
{% endblock %}
```

Submission is HTMX (`hx-post` on the form). The modal **never closes on
validation failure** : the partial returns with errors re-rendered and
the user keeps every value.

#### Multi-step

For a form too large for one viewport : split it into steps along the
[field grouping](#field-grouping). Each step is one column of fields,
short enough to fit without scrolling. The header carries the step
indicator; the footer carries Previous / Next and the action. Moving
between steps happens in the page and never loses input on either
direction. A step may open with one sentence saying what it is about.

A step that carries a `key` is also a **section** of the record : it opens
on its own (`?section=<key>`) from the card of the detail page that shows
it, as a single-step dialog named after it. Saving it writes its fields
and leaves the rest of the record untouched.

Order the steps so the most identifying fields come first (Identity), and
the optional or relational ones come last - a user who abandons after
step one has still given the essentials.

#### Pairing short fields

Two short, tightly related fields (e.g. `type` + `category`, or an icon
picker + a name) may share a row via a Bootstrap grid inside the step.
Never split a long textarea or a rich-text area : it takes the full
width. In the declarative engine this is expressed by nesting a list
inside the step's fields, with an optional width per cell (`"auto"` or a
1-12 Bootstrap span):

```python
Step(_("Identity"), "diagram-3", [
    [("icon", "auto"), "name"],   # icon (narrow) + name (fills) on one row
    "description",                # full-width field
])
```

### Field grouping

Group fields by **meaning**, not by widget type. The grouping drives both
the visual order within a step and the split into steps when a form goes
multi-step. A group names one concept with an icon + a short title in the
action-oriented voice of [Voice and tone](#voice-and-tone) ("Analysis",
not "Step 2"; "Identity", not "Basic info").

| Group | Typical fields |
| --- | --- |
| **Identity** | name, reference, type, category, scopes, owner |
| **Analysis** | levels, scores, descriptions, rationale |
| **Status** | workflow status, planned dates, assignees |
| **Relations** | linked assets, risks, frameworks, suppliers |
| **Tags** | free-form classification only |

Rules:

- One group, one step (when multi-step). A group with more than ~6 fields
  usually splits into two steps.
- A single-step form still orders its fields by these groups, top to
  bottom.
- Identity leads; Tags and Relations trail.

### Required vs. optional

- Required fields carry a trailing `*` next to the label (separated by a
  space). No extra helper text saying "Required" - the asterisk is the
  signal.
- Don't mark optional fields ("optional" label, parentheses, etc.). If
  most of the form is optional, mark only the few required fields. If
  most fields are required, that's already the default expectation.
- The asterisk inherits the label's grey - it's a marker, not an alarm.
  Avoid `<span class="text-danger">*</span>`.

### Actions

#### Order, style, hierarchy

The actions live in the **sticky modal footer**, never inline among the
fields.

| Position | Style | Action |
| --- | --- | --- |
| Left (`me-auto`) | `btn btn-secondary` | **Cancel** (escape hatch). Always present; dismisses the modal and restores the underlying context. |
| Right | `btn btn-primary` | **Create** on a creation, **Save** on an edit (primary CTA). Carries `<i class="bi bi-check-lg me-1"></i>`. |

On a **multi-step** form the footer gains **Previous** and **Next**, to
the left of the action. Creating : Next is primary on intermediate steps
and the last step swaps it for **Create**. Editing : **Save** is there on
every step and Next is secondary. Cancel is always reachable. Previous
never loses input.

#### Destructive actions

Never put a destructive button beside Save. Delete, archive and reject
open their **own confirmation modal** (see [Delete](#delete)). They use
`btn btn-danger`.

#### Sticky footer

The footer is pinned to the bottom of the modal with a soft gradient mask
so the content fades into it rather than colliding. Because the form
never scrolls past one step, the primary action is always in view.

### Create and edit

Create and edit are **two forms**, not one template branching on
`instance.pk` (see [One form per action](#one-form-per-action)). The
shell, the field anatomy and the footer are shared, so the two read
identically; only the form class, the endpoint and the title differ.

- Create starts empty, focuses the first field, and asks for **what makes
  the record exist** : six fields at most, on one screen. A question that
  cannot have an answer is not asked (the parent of the very first scope).
  What can wait is filled in on the record page, which lists it.
- Edit pre-fills from the `ModelForm`. Never repeat a stored value in a
  placeholder or helper - the user already sees it in the control. The
  whole form opens from the page header; each card of the page opens its
  own section.
- Audit-relevant fields (status, approval, history) stay visible in edit,
  readonly where appropriate. Never silently strip them.
- The modal title states the action and the object : **New risk** /
  **Edit risk**, never "Risk form" or "Create".

### Delete

Deletion is a **confirmation modal**, layered over the dimmed interface
like every other form - never a separate page. The canonical pattern:

```django
{% extends "includes/modal_form.html" %}
{% block modal_form_title %}{% trans "Delete decision" %}{% endblock %}
{% block modal_form_fields %}
  <p>
    {% blocktrans with ref=object.reference title=object.title %}
    Delete decision <strong>{{ ref }} - {{ title }}</strong>?
    {% endblocktrans %}
  </p>
  <p class="text-muted">
    {% trans "This action cannot be undone. The 4 linked actions will become orphaned." %}
  </p>
{% endblock %}
{% block modal_form_actions %}
  <button type="button" class="btn btn-secondary me-auto" data-bs-dismiss="modal">{% trans "Cancel" %}</button>
  <button type="submit" class="btn btn-danger">
    <i class="bi bi-trash me-1" aria-hidden="true"></i>{% trans "Delete permanently" %}
  </button>
{% endblock %}
```

Rules:

- Always name the object in the confirmation sentence (`Delete framework
  "ISO 27001"?`), never a generic "this item".
- Spell out the consequence: "This action cannot be undone", "12 linked
  risks will be unassigned", "The 3 child sites will move to no parent".
- Verb on the button: **Delete**, **Archive**, **Remove**, **Reject**.
  Never "OK", "Yes", "Confirm".
- Cancel on the **left**, the destructive button on the right - the same
  order as Cancel / Save; muscle memory wins. The shared shells
  (`includes/confirm_delete_modal.html`, `includes/confirm_delete_page.html`)
  already lay this out : extend them rather than writing the footer.

### Widgets

| Need | Widget | Notes |
| --- | --- | --- |
| Short text | `<input type="text">` (`.form-control`) | Default. |
| Long text | `<textarea>` (`.form-control`) | Auto-upgraded to **pell** rich text on page load (frosted glass field, Bootstrap-Icons toolbar, semantic attribute-free HTML). Stored content is sanitized with **DOMPurify** before being seeded into the editor. Opt out with `.no-richtext`. |
| Enumerated value | `<select>` (`.form-select`) | Auto-upgraded to **TomSelect** for searchable single-select where appropriate. |
| Tags | `<select multiple name="tags">` | Always **TomSelect** with the create plugin, initialised by `base.html`. |
| Date | `<input type="date">` (`.form-control`) | Native picker; format `YYYY-MM-DD`. |
| Datetime | `<input type="datetime-local">` | Same conventions; UTC stored, local shown. |
| Boolean | `<input type="checkbox">` (`.form-check-input`) | Wrap in `.form-check` with the label on the right. |
| Scope tree | Custom radio / checkbox tree | See `templates/includes/scope_tree.html`. |
| File upload | `<input type="file">` | The parent `<form>` must set `enctype="multipart/form-data"`. |

Widget enhancements (TomSelect, pell) are wired centrally in
[`templates/base.html`](../../templates/base.html). Never load them
manually inside a template.

### Validation

- **Server-side is the source of truth.** Always validate in the view,
  even when client-side hints exist. Browser `required` / `pattern`
  attributes are nice-to-have, not load-bearing.
- Field-level errors are rendered as `.invalid-feedback.d-block` directly
  under the control.
- Form-level errors (`form.non_field_errors`) render as a single
  `<div class="alert alert-danger">` at the top of the form, before the
  first field.
- HTMX submissions return the same partial with errors re-rendered; the
  modal stays open and the user keeps their input.
- On a multi-step form, a failed step keeps the user on that step with its
  errors shown; the step indicator marks the step as incomplete rather
  than done.
- The ARIA polite region `#hx-live` announces the error count after each
  HTMX submit. Screen readers hear "3 fields need attention" without
  having to re-scan the form.

### Accessibility in forms

- Every control has an associated `<label>` via `for` / `id_for_label`.
  Never use a placeholder as a label.
- Errors are programmatically associated with the field via Bootstrap's
  `.invalid-feedback` adjacency. When the field carries `.is-invalid`,
  the message is announced.
- Tab order follows visual order. No `tabindex` overrides.
- The first input of a fresh form receives focus on render (`autofocus`
  on the first non-disabled field).
- Date inputs use `type="date"` so screen readers and mobile keyboards
  pick the right affordance.
- Touch targets ≥ 36 px (current input height range is 36 to 42 px).
- Required state is conveyed both visually (trailing `*`) and
  semantically (`required` attribute carried by the widget).
- Disabled inputs stay reachable in the tab order; truly hidden inputs
  use `display: none` and `aria-hidden="true"`.
- The modal traps focus while open and returns focus to the trigger when
  it closes. Escape and the scrim both dismiss it, equivalent to Cancel.
- The step indicator marks the current step with `aria-current="step"`;
  the completion meter exposes its count via `aria-label` so the progress
  is heard, not only seen.

### Copy

Form labels and helpers follow the [Voice and tone](#voice-and-tone)
section. Concrete rules for forms specifically:

| Bad | Good |
| --- | --- |
| `Name` (label on a risk form) | `Risk name` |
| `Required` (help text) | (just the trailing `*`) |
| `Invalid input` (error) | `Use a date later than the start date.` |
| `Please fill out this field.` (browser default) | `Fill in "Name".` |
| `Name of the scope.` (helper under *Name*) | `For example "Head office" or "The whole company".` |
| `RTO` (label) | `Recovery time objective (RTO)` |
| `Saving...` (button while submitting) | The button stays "Save"; the form-wide spinner via `hx-disabled-elt` carries the loading signal. |
| `Are you sure?` (delete) | `Delete framework "ISO 27001"? 12 requirements and 4 assessments will become orphaned.` |
| `OK` (button) | `Save`, `Create the risk`, `Approve`, `Delete permanently` |

---

## Motion and transitions

Intentional motion, never decorative. Always honours
`prefers-reduced-motion` (global guard in `base.html`).

### Easing

| Token | Cubic-bezier | Usage |
| --- | --- | --- |
| `--ease-out` | `cubic-bezier(0.16, 1, 0.3, 1)` | Appearances, hovers, scrolls. The default. |
| `--ease-in-out` | `cubic-bezier(0.65, 0, 0.35, 1)` | Theme / mode transitions. |
| `--transition-spring` | `cubic-bezier(0.34, 1.56, 0.64, 1)` | Light attention pop-ins, very rare. |

### Durations

| Token | Value | Usage |
| --- | --- | --- |
| `--transition-fast` | 150 ms | Colour on hover, focus rings. |
| `--transition-normal` | 220 ms | Surface transitions, opacity. |
| `--transition-slow` | 320 ms | Content slides (drawer, page fade-in). |

### Reusable animations

Defined in `static/css/cairn/08-motion.css`, applied via utility classes.

| Class | Effect | Duration |
| --- | --- | --- |
| `.fw-fade-in` | Opacity 0→1 | 220 ms |
| `.fw-slide-up` | Opacity 0→1 + 8 px translateY | 320 ms |
| `.fw-pop` | Opacity 0→1 + scale 0.96→1 | 350 ms (spring) |
| `.fw-stagger > *` | Slide-up with cascading delay (40 ms per child via `--i`) | 320 ms |

### Automatic behaviour

On page load, major elements (`page-header`, `h1`, `h2`, `card`, `alert`,
`row`, `table-responsive`, `stat-card`) automatically play `fw-slide-up`
with a slight stagger (40 / 80 / 120 / 160 ms) to give the impression of
"page being built" rather than abrupt appearance.

### Motion rules

- No animation longer than 400 ms outside page transitions.
- No perpetual decorative animation (rotating loaders OK, but no ambient
  pulses running continuously).
- `prefers-reduced-motion: reduce` collapses all animations and
  transitions to 0.001 ms (global guard in place).

---

## Accessibility

The app targets WCAG 2.2 AA. See also `/styleguide` which documents the
criteria covered.

### Criteria covered by default

| Criterion | How | Level |
| --- | --- | --- |
| 1.4.3 Minimum contrast | Every text token reads at 4.5:1 on every surface in both themes; text uses the ink tokens, never a fill | AA |
| 1.4.11 Non-text contrast | Focus ring (`--focus-ring`) at 3:1 or more on every surface | AA |
| 2.1.1 Keyboard | Every acting link has an `href`, every control is a real button; what the mouse does by dragging has a button (dashboard widgets) | A |
| 2.4.1 Bypass blocks | *Skip to main content* is the first stop of the keyboard | A |
| 2.4.7 Focus visible | Global `:focus-visible` rule, 2 px neutral ring; a component that draws its own uses the same token | AA |
| 2.3.3 Reduced motion | Global guard `prefers-reduced-motion: reduce` | AAA |
| 4.1.3 Status messages | ARIA polite region `#hx-live` announces every HTMX mutation | AA |
| 4.1.2 Name, Role, Value | Command palette in combobox pattern; every control has an accessible name; a form control in a grid takes its column as `aria-label` | A |
| 1.3.1 Info and relationships | Named landmarks (sidebar, main navigation, main), one `h1` per page and card titles as `h2` | A |
| 2.4.4 Link purpose | Descriptive `aria-label` on every icon-only button | A |
| 2.5.8 Target size | Icon-only buttons at 36×36 px, calendar events 24 px tall, above the 24×24 minimum | AA |

### How it is checked

Three layers, from the cheapest to the most faithful (see
`docs/technical/testing.md`) :

1. **The tokens** : `core/tests/test_contrast.py` recomputes every text /
   surface ratio from `00-tokens.css` and refuses a fill token used as text.
2. **The markup of every page** : the interface sweep parses each page for an
   image without `alt`, a control without a name, a link without `href`, a
   form control without a label.
3. **The rendered pages** : `scripts/a11y_audit.py` runs axe-core in a browser
   on every page of the screenshot set, in both themes, in CI.

### Commitments

- All labels are translatable (never hard-coded without `_()` or
  `{% trans %}`).
- Decorative icons carry `aria-hidden="true"`.
- Icon-only buttons carry a descriptive `aria-label`.
- Interactive elements have a target size ≥ 24×24 px.
- Transitions vanish when the user requests
  `prefers-reduced-motion: reduce`.
- The app is fully usable from the keyboard (tab, shift+tab, escape,
  enter, cmd+k for the command palette).
- A category colour (calendar) is a tint and a marker; the text on it stays
  in the text colour, so any hue reads in both themes.
- An opacity is never used to quieten a text : it lowers its contrast
  unseen. Use `--text-muted`, or a lighter weight where the text sits on a
  tint (the parent scopes of a scope pill).

---

## Voice and tone

Cairn speaks to professionals who know their craft. The tone is:

- **Sober**: no superlative ("awesome", "great", "best"), no emoji in
  the interface (they are fine in release notes and docs).
- **Precise**: "Risk assessment" rather than "assessment"; "approved by
  X on DD/MM/YYYY" rather than "validated".
- **Action-oriented**: a button names what it does and to what ("New
  risk", "Save", "Declare an incident"), never a bare word ("New"). The
  [glossary](glossary.md) gives the verb of each act.
- **Bilingual by default**: every string is translated to French and
  English. When in doubt, the French follows the ANSSI / CNIL / ISO
  vocabulary ("exigence", "périmètre", "partie intéressée").
- **One thing, one name**: the [glossary](glossary.md) gives the word for
  each notion, the acronyms spelled out and the verb of each act. The
  interface follows it, the application shows it on its *Glossary* page,
  and a test refuses the spellings it retires.
- **Plain words first**: the help of a page says what the thing is in one
  sentence, gives an example, then says what to do. An acronym comes
  after its words, in brackets, or is not used.

### To avoid

- ❌ "Click here"
- ❌ "You have X errors" (prefer "X requirements non-compliant")
- ❌ Unnecessary anglicisms in French strings ("checker", "splitter",
  "ownership").

### Concrete examples

| Bad | Good |
| --- | --- |
| "Oops, something went wrong" | "The record failed to save. Check the highlighted fields." |
| "Validated ✓" | "Approved by Alice Dupont on 2026-05-30" |
| "Empty" | "No risk recorded yet. Open an assessment to create one." |
| "New" | "New requirement" |
| "This page presents the selected supplier with its criticality" | "Everything you know about one supplier" |
| "RTO" as a label | "Recovery time objective (RTO)" |

---

## Assets and files

### Logos

- [`mark.svg`](./mark.svg) - primary mark (≥ 24 px)
- [`mark-sm.svg`](./mark-sm.svg) - small mark / favicon (≤ 22 px)
- [`wordmark.svg`](./wordmark.svg) - CAIRN wordmark with signature dot

### Live styleguide page

- `/styleguide` (accessible after login) - renders all shared
  components in their variants. The runtime reference, updated
  automatically as components evolve.

### Design sources

- Palette, shadows, radii and transitions are defined in
  `static/css/cairn/00-tokens.css` (`:root` block and `[data-bs-theme="dark"]`).
- Shared components (badge, page_header, empty_state, etc.):
  `core/templatetags/ui.py` + `templates/components/`.
- This guide: `docs/brand/brand-guidelines.md`.

### Evolution

Any change to the palette, motion tokens or core components must:

1. Be discussed and approved before execution (transverse impact).
2. Update both this guide AND the `/styleguide` page.
3. Be entered in the `CHANGELOG.md`.

---

_Last updated: 2026-12-06 (the Ardoise palette, Atkinson Hyperlegible, mineral components). Cairn (formerly Fairway)._
