# Finding your way

## The sidebar

**The sidebar**, the column on the left, is the navigation. At its top the
scope you work on (when you reach more than one), the search, then three entries you use every day (the dashboard, the calendar,
your tasks), then one line per module, its icon and its name, and at its foot
your account and your notifications. What you see depends on your
permissions : a page you cannot open is absent rather than disabled, and a
module with nothing for you is not shown at all.

| Section | Pages |
| --- | --- |
| **Governance** | Scopes, issues, stakeholders, objectives, SWOT analyses, roles, activities, indicators, management reviews, reports |
| **Assets and suppliers** | Essential assets, support assets, sites, suppliers, contracts, certificates, dependencies |
| **Risk management** | Assessments, risks, treatment plans, acceptances |
| **Compliance** | Frameworks, requirements, audits, nonconformities, action plans, controls and their tests, documents and acknowledgement campaigns |
| **Training and awareness** | Training courses, competencies, training campaigns, the competency matrix |
| **Business continuity** | Impact analyses, continuity plans, exercises, activations |
| **Incidents** | Incidents, security events, notification obligations, response plans |
| **Reference data** | What the registers draw on, set up once and rarely opened : asset groups, supplier types, risk criteria, threats, vulnerabilities, requirement mappings, reporting authorities, obligation templates |
| **Administration** | Company, users, groups, permissions, tags, lifecycles, calendar subscriptions, Trust Center, Ask Cairn, the access and action logs |

A click on a module opens its pages beneath its name, without leaving the
page you are on, and folds the module that was open : one module is open at a
time. The module of the page you are on opens by itself, and its page stays
marked while you are on one of its records. Reference data and
administration come last, after a separator. Beside each page of an open
module, the number of records its list shows when you open it.

### Working on one scope

When you reach more than one scope, the top of the sidebar names the scope
the interface is focused on (*All scopes* at first). Choose one, and every
list, and the numbers beside the pages, keep only what is filed under that
scope or one of its sub-scopes. It narrows what you see and never widens it :
the scopes offered are the ones you reach, a record outside the focus still
opens from a link, and the REST API and the MCP tools are not affected. The
choice lasts until you sign out; *All scopes* brings everything back.

The button beside the name Cairn folds the sidebar into a rail of icons,
leaving more room to the page; hover an icon, or reach it with `Tab`, and its
name shows beside it, and a click on a module opens the sidebar on its pages.
The device remembers the choice.

On a phone or a tablet, a bar at the top of the screen holds the search and
the menu button, which opens the sidebar.

Two entries cover several lists of the same subject. **Indicators** opens on
the organizational ones and **Dependencies** on those between assets; a row of
links under the page title switches to the other views (technical indicators;
supplier, site and graph views of the dependencies).

Every page carries a breadcrumb built from this same tree, so a detail page
always tells you where it sits : `Governance > Organization > Stakeholders >
STKH-1`.

## Global search

The search (at the top of the sidebar, or `Ctrl K`) looks across every module you have access to :
scopes, assets, risks, requirements, incidents, suppliers, and the rest. Results
are grouped by type, and they are filtered by your permissions and scopes, so
search never reveals a record a list would have hidden.

Searching by **reference** is the fastest way to reach a known record. Every
record carries one, and they are stable : `RISK-42`, `INCD-7`, `ASST-15`.

The search also answers **a word**. Type the name you know a thing by
(*audit*, *vendor*, an acronym such as *RTO*) and a *Glossary* group gives the
name the application uses for it, with its definition one click away.

## The words : the help of a page and the glossary

Every register and every record page opens on a short **help**, titled with
the name of the page : one sentence that says what the thing is, an example,
and what to do first. Close it once
you know; a *Help on this page* button stays in its place and brings it back,
on the tenth day as on the first.

![A register and its help](../screenshots/scopes-help.png)

The **Glossary** (your account menu, or the link at the foot of every help)
lists the words the application uses and what they mean, then the acronyms
spelled out. One thing has one name everywhere : each entry also gives the
other names people know it by, so that a word from a standard, from another
tool or from everyday speech leads to the right page.

![The glossary](../screenshots/glossary.png)

## The command palette

The palette is the keyboard route to anything. Open it from the header, type,
and it matches both navigation targets and records.

If [Ask Cairn](ask-cairn.md) is enabled, the palette also takes **questions** in
plain language : "Which decisions were made at the last management review?".
The answer cites real records, and it can only cite records you were already
allowed to read.

## The tasks board

![The tasks board](../screenshots/tasks-board.png)

A single To do / Doing / Done board that aggregates the work items scattered
across modules : compliance action plans, risk treatment actions, audits, risk
assessments and incidents. It is the answer to "what is actually on my plate",
which no single module can give you because the work is spread across five of
them.

The board is deliberately **read-only**. There is no drag-and-drop, because a
card's column is derived from the real record's status or lifecycle step, and
moving work is a governed transition that belongs on the record's own page where
the permission gate and the comment requirement live. Click a card to go there.

Cancelled and archived items drop off the board entirely rather than piling up
in a fourth column.

## The calendar

![The calendar](../screenshots/calendar.png)

Dated obligations, in one place : review dates, audit windows, target dates,
acceptance expiries, notification deadlines. Each kind of record has its
colour, shown as a tint and a rule on the left of the event; the chips above
the grid show or hide a kind.

It can be **subscribed to** rather than merely read. Administration -> Calendar
subscriptions issues a personal iCal feed you can add to Outlook, Google
Calendar or Apple Calendar, so deadlines appear where you already look for them.
The feed is tied to a token; revoking the subscription invalidates it.

## Lists, filters and sorting

Every list supports search, column sorting and filtering. Two behaviours are
worth knowing.

**Sorting is remembered.** Your choice of column and direction is stored on your
account per list, so a list you always read by target date stays that way across
sessions and devices.

**Filters can be saved.** A filter combination you use repeatedly can be named
and kept, and optionally shared with everyone. Saved filters turn "the query I
rebuild every Monday" into one click.

## Notifications

The bell in the header. Cairn notifies you about things that need a decision
from you : an element pending validation, a Trust Center document request. It
does not notify you about everything that changes, which is deliberate : a
notification stream nobody reads is worse than none.

## History

Every record has a **History** view showing its complete change trail : field
differences, approvals and lifecycle transitions, with who and when.

This is not a debugging aid, it is the audit surface. When an auditor asks
"who validated this and on what date", this is the screen that answers.

## Themes and language

The theme follows your operating system by default, and can be pinned to light
or dark from your profile. The language is English or French, stored on your
account.

Note that the **data** is not translated. A requirement written in French stays
in French for an English user; only the interface changes.

## Keyboard and readability

The first press of `Tab` on any page offers **Skip to main content**, which
jumps over the rail and the panel, and the element that has the focus is always outlined.
Links, buttons, menus and forms work from the keyboard; on the dashboard, the
arrow buttons of a tile do what dragging does. Texts meet the WCAG 2.2 AA
contrast level in both themes, status badges included, whatever accent colour
your organisation has chosen.

## About this instance

**About**, in the account menu at the foot of the rail, opens a small dialog stating the version
you are running, the licence (AGPL-3.0-or-later) and where the source code is.

Under **Accessibility**, the same dialog says what Cairn claims and what it
does not : it is built to meet WCAG 2.2 at level AA, three automated checks
hold that on every change, and its conformance has not been assessed by a
person against every criterion, so full conformance is not claimed. If you
meet a barrier, the link below the statement is where to report it. If your
organisation must publish an accessibility declaration for the service it runs
(the RGAA in France asks for one), that declaration is yours to make after your
own audit : this statement is not it.

Expand **Open source libraries** to see the third-party components Cairn is
built on, grouped into backend, frontend and development tooling. Each one
carries the version this instance actually runs and links to its official
repository, which is what an auditor asking for a component inventory usually
wants.
