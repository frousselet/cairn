# Business continuity

The register of your **business continuity** : which activities the
organisation cannot do without, how fast each must come back, which plan
brings it back, whether that plan was exercised, and what happened when it was
really used. It covers ISO/IEC 27001:2022 A.5.29 and A.5.30, ISO 22301 clauses
8.2 to 8.5, NIS2 article 21.2 c and DORA articles 11 and 12.

Open it from the **Business continuity** section of the sidebar, between
Training and awareness and Incidents : *Impact analyses*, *Continuity plans*, *Exercises*
and *Activations*. Each entry appears only if your group can read it.

## Impact analyses

A **business impact analysis** (BIA) holds one **entry** per critical activity
or essential asset. Each entry scores, from 1 (negligible) to 4 (critical), how
much a disruption hurts in each category (financial, operational, legal and
regulatory, reputational, health and safety) as it lasts : 4 hours, 24 hours,
72 hours, a week, a month by default. A score never goes down as the
disruption lasts.

Each entry then sets three figures, in hours :

- the **maximum tolerable downtime** (MTD) : beyond it, the damage is no longer
  acceptable. The page suggests the start of the first window where a score
  reaches 3, and leaves the decision to you;
- the **recovery time objective** (RTO) : how fast it must come back, never
  more than the MTD;
- the **recovery point objective** (RPO) : how much data may be lost.

An entry also records the minimum service level, the peak periods and what it
depends on : support assets, suppliers, sites.

### Create an analysis

**New impact analysis** asks for its scopes, its name and its owner. You land
on its page : **Add an entry** for each activity or essential asset, then
**Score the impacts** on each line. The analysis is submitted once every entry
has its three figures.

### Its lifecycle

An analysis is a **draft** while you fill it in, then **in review**, then
**validated**. Validating it writes the figures of each essential asset entry
onto the asset, with a change reason naming the analysis, and supersedes the
analysis previously validated on the same scopes. Entries can only be changed
in draft. The analysis reminds its owner when its review date comes.

## Continuity plans

A **continuity plan** (business continuity, disaster recovery, crisis
management, information systems continuity) says how the organisation keeps
going or comes back. It covers activities, essential assets, support assets
and sites, and holds a recovery strategy, activation criteria, the formal plan
document and the requirements it answers.

Its **recovery steps** are ordered. Each has a title, the role that owns it and
a target time in minutes after activation. Use the arrow buttons to change the
order while the plan is a draft.

### Create a plan

**New continuity plan** asks for its scopes, its name, its type and its owner.
You land on its page, which opens on **To complete** : choose what the plan
covers, add a recovery step, fill in the strategy and the activation criteria,
link the plan document.

### Its lifecycle

A plan is a **draft**, then **in review**, then **active** once approved.
Approving it sets the date of its first exercise, one exercise period later. To
change an active plan, **Revise** it with a comment : it goes back to draft and
is approved again. A plan is **retired** with a comment, never while it is
activated.

### RTO not met

The page compares the target time of the last step with the smallest RTO of
what the plan covers, read from the latest validated analysis. When the plan
takes longer, it reads **RTO not met** on its page, in the list and on the
dashboard. Approval is still possible : the gap is a risk to treat.

## Exercises

An **exercise** tests an active plan : a tabletop, a walkthrough, a
simulation, a technical recovery or a full interruption. **Plan an exercise**
from the plan page, or **New exercise** from the list.

Once it has taken place, record the date, the outcome (success, partial, fail),
the achieved recovery time and, for a partial or failed exercise, the lessons
learned, then **Record results** : the results are frozen. Validating the
exercise moves the plan's next exercise date by one period. A plan whose next
exercise date has passed reads **Exercise overdue**.

From a validated partial or failed exercise, **Raise a finding** creates one
finding in Compliance, filled from the lessons learned and linked to the
plan's requirements.

## Activations

An **activation** records a real use of a plan. **Activate** on an active plan,
or **Activate a plan** from an incident page, asks why. The plan owner and the
people assigned to the roles of its steps are notified.

While the activation is active, **Add to the log** appends a dated line, and
**Reached** marks a recovery step done. The log is never edited or deleted.
**Stand down** ends the activation with a comment and records the achieved
recovery time, from the activation to the last step reached.

## Elsewhere in Cairn

- The pages of activities, essential assets, support assets, sites and
  incidents show a **Continuity** card : the latest validated figures, the
  plans that cover them and their activations.
- The **dashboard** has a *Business continuity* widget : active activations
  first, then plans whose RTO is not met and plans whose exercise is overdue.
- The **calendar** shows the next exercise due of each active plan, the
  planned exercises and the review date of each validated analysis.
- The **tasks board** lists your planned exercises and the steps your roles own
  in an active activation.
- Two predefined **indicators** measure the continuity plans exercised on time
  and the critical activities covered by a plan.
