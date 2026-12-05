# Training and awareness

Who has been trained, on what, and who is still up to date : the evidence that
ISO/IEC 27001 clauses 7.2 and 7.3 (and Annex A control A.6.3) ask for, and the
training of the management body and of the staff that NIS2 articles 20 and 21
require.

Open it from the **Training and awareness** section of the sidebar : *Training
courses* is the catalogue, *Competencies* is what each role or group must know,
*Training campaigns* is who was asked to follow what, and *Competency matrix*
is who is up to date. Every entry appears only if your group can read it.
**My trainings**, in your user menu, is for everyone.

## Training courses

A **training course** is something people follow : the annual awareness module,
a phishing simulation, a classroom session on incident handling. It has a type
(awareness, phishing simulation, technical, regulatory, onboarding,
management), a delivery mode (e-learning, classroom, webinar, simulation,
reading), an expected duration, who delivers it (a team, or a supplier of the
register), and the requirements and documents it serves.

Two settings decide how a completion counts :

- **Validity (months)** : how long a completion stays valid before it must be
  renewed. Leave it empty for a course that never expires.
- **Pass mark** : the score, out of 100, below which a recorded completion is a
  **fail**. Leave it empty for a course without a test.

A course may also **allow self-attestation** : each person then declares it
completed themselves, by confirming a sentence (*I have completed {title}.* by
default). Keep it for a reading or a short e-learning; a test or a session is
recorded by its trainer.

**New training course** asks, on one screen, for the title, the type, the
delivery mode, the validity, the owner and the scopes. The rest is filled in on
the course page. A course is **activated** before a campaign can deliver it,
and **retired** (with a comment) when it is no longer given.

## Competencies

A **competency** is what the organisation requires a role or a group to know :
security awareness for everyone, incident handling for the on-call team. It
names :

- **Required for** : the roles whose assigned users, and the groups whose
  active members, must hold it;
- **Satisfied by** : the courses whose completion gives it. Any one of them
  is enough, for as long as the completion is valid.

A competency cannot be activated before it names at least one course and one
role or group : its page lists what is missing under **To complete**.

For each person who must hold it, a competency is in one of four statuses,
always computed from the completions, never typed :

| Status | Meaning |
| --- | --- |
| Up to date | Their latest completion of a satisfying course is still valid |
| Expiring | It stops being valid within 60 days |
| Expired | It is no longer valid |
| Missing | They have never completed a satisfying course |

Only a **completed** enrolment counts. A later fail does not remove a
competency that a previous completion still holds.

## Training campaigns

A **training campaign** asks a group of people to follow one course by a due
date, and keeps the record of who did. **New training campaign** asks for the
name, the course (an active one), the due date and the scopes; the audience,
the message and the session (date, place, trainer) are set on the campaign
page.

**Launch** the campaign when it is ready. The audience (named users, groups,
roles) is resolved **once**, at launch, into one **enrolment** per active
person, and each of them receives a request by notification and email. A later
change to a group or a role does not change who was enrolled : **Add
newcomers** re-resolves the audience on demand and enrols only the people who
have no enrolment yet. Once launched, the course and the audience can no longer
change.

An enrolment is completed in one of three ways :

- **Record completions** : the trainer ticks the people who completed the
  course, with a date and, if there is a test, a score. A score below the pass
  mark records a fail.
- **Import completions** : the export of a learning platform or of a phishing
  simulation tool, as a CSV with the columns `email`, `completed_on`
  (YYYY-MM-DD), and optionally `score` and `result` (`completed` or `failed`).
  Cairn first shows what each line will do (complete, fail, already recorded,
  unknown person, not in the audience, invalid line); nothing is recorded
  before you confirm. Each imported enrolment keeps the name of the file and
  its SHA-256 fingerprint.
- **Self-attestation**, from *My trainings*, when the course allows it.

A completion date can be up to 90 days before the launch (a session held just
before the campaign was opened) but never in the future. An enrolment that is
completed, failed, excused or expired never changes again : it is evidence.
**Excuse** a person who left or is absent for a long time, with a reason : the
enrolment leaves the completion rate.

**Close** the campaign when it is over. Its pending enrolments become
**expired**, and its **completion rate** (completed / all enrolments except the
excused ones) is frozen. Failed enrolments count in the denominator.

Reminders go out on their own : seven days before the due date and the day
after it, once each, to the people who have not completed the training yet.

## The competency matrix

The **Competency matrix** has one row per person who must hold at least one
active competency, and one column per competency : each cell shows the status,
the date of the completion and its end of validity. Filter it by scope, role or
status (for example, every **expired** cell), and export it as CSV for an
auditor.

## My trainings

Everyone sees, in the user menu, **My trainings**, with the number of trainings
to complete : the enrolments of the running campaigns, soonest due date first
(with **I have completed this training** when the course allows it), the
competencies required of them with their validity, and their history.

When one of your competencies is about to expire, you receive a notification,
with the running campaigns that would renew it; the owner of the competency
receives a copy.

## Elsewhere in Cairn

- The **dashboard** offers a *Training* widget : the campaigns running with
  their completion rate, the competency coverage, and the competencies expired
  or missing.
- The **calendar** shows the due dates of the campaigns and the dates of their
  sessions, under *Training*.
- The **tasks board** shows your trainings to complete in *To do*.
- Two **predefined indicators** follow the training completion rate and the
  competency coverage.
- The **management review** has a *Training and awareness* card : the campaigns
  closed in the review period with their completion rate, the competency
  coverage and the people with an expired competency.
- The REST API (`/api/v1/training/`) and the MCP server expose the same
  records and the same rules.
