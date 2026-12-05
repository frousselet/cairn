# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
"""What the training module does beyond a single row : the CSV import of
completions (RG-TRN-12, RG-TRN-13), shared by the interface, the REST API and
the MCP server, so the three surfaces apply the same rules.
"""

import csv
import datetime
import hashlib
import io
from dataclasses import dataclass, field

from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils.translation import gettext as _, gettext_lazy

from core.lifecycle import DomainRefusalError
from training.constants import (
    CAMPAIGN_RUNNING,
    IMPORT_MAX_BYTES,
    IMPORT_MAX_LINES,
    EnrolmentChannel,
    EnrolmentStatus,
)

# The outcome of one line of an import, in the order of the report.
OUTCOME_COMPLETE = "complete"
OUTCOME_FAIL = "fail"
OUTCOME_ALREADY_DONE = "already_done"
OUTCOME_UNKNOWN_PERSON = "unknown_person"
OUTCOME_NOT_IN_AUDIENCE = "not_in_audience"
OUTCOME_INVALID = "invalid"

OUTCOME_LABELS = {
    OUTCOME_COMPLETE: gettext_lazy("Completes the enrolment"),
    OUTCOME_FAIL: gettext_lazy("Fails the enrolment"),
    OUTCOME_ALREADY_DONE: gettext_lazy("Already recorded"),
    OUTCOME_UNKNOWN_PERSON: gettext_lazy("Unknown person"),
    OUTCOME_NOT_IN_AUDIENCE: gettext_lazy("Not in the audience"),
    OUTCOME_INVALID: gettext_lazy("Invalid line"),
}

APPLIED = (OUTCOME_COMPLETE, OUTCOME_FAIL)


@dataclass
class ImportLine:
    line: int
    email: str
    outcome: str
    why: str = ""
    completed_on: datetime.date | None = None
    score: int | None = None
    result: str | None = None
    enrolment: object = None

    @property
    def outcome_label(self):
        return OUTCOME_LABELS[self.outcome]

    def as_dict(self):
        return {
            "line": self.line, "email": self.email, "outcome": self.outcome,
            "outcome_label": str(self.outcome_label), "detail": self.why,
            "completed_on": self.completed_on.isoformat() if self.completed_on else None,
            "score": self.score, "enrolment_id": str(self.enrolment.pk) if self.enrolment else None,
        }


@dataclass
class ImportReport:
    file_name: str
    sha256: str
    dry_run: bool
    lines: list = field(default_factory=list)

    @property
    def summary(self):
        data = {key: 0 for key in OUTCOME_LABELS}
        for line in self.lines:
            data[line.outcome] += 1
        return data

    @property
    def applied(self):
        return sum(1 for line in self.lines if line.outcome in APPLIED)

    def as_dict(self):
        return {
            "file_name": self.file_name, "sha256": self.sha256, "dry_run": self.dry_run,
            "summary": self.summary, "applied": 0 if self.dry_run else self.applied,
            "lines": [line.as_dict() for line in self.lines],
        }


def _parse_date(value):
    value = (value or "").strip()
    for fmt in ("%Y-%m-%d", "%d/%m/%Y"):
        try:
            return datetime.datetime.strptime(value, fmt).date()
        except ValueError:
            continue
    return None


def _decode(data):
    if isinstance(data, str):
        return data
    for encoding in ("utf-8-sig", "cp1252"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise DomainRefusalError(_("The file is not a text file."))


def import_completions(campaign, user, data, *, file_name="", dry_run=True, channel=EnrolmentChannel.IMPORT):
    """RG-TRN-12 / -13 : read a CSV (``email``, ``completed_on``, optional
    ``score`` and ``result``) and report, line by line, what it does to the
    campaign. Only ``dry_run=False`` changes rows, and only pending rows of
    persons in the audience. Formulas are never evaluated : every cell is
    read as text.
    """
    if campaign.workflow_state != CAMPAIGN_RUNNING:
        raise DomainRefusalError(_("Completions can only be imported into a running campaign."))
    raw = data.encode("utf-8") if isinstance(data, str) else bytes(data)
    if len(raw) > IMPORT_MAX_BYTES:
        raise DomainRefusalError(_("The file is larger than 2 MB."))
    text = _decode(raw)
    sha256 = hashlib.sha256(raw).hexdigest()
    sample = text[:2048]
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t")
    except csv.Error:
        dialect = csv.excel
    reader = csv.DictReader(io.StringIO(text), dialect=dialect)
    headers = [h.strip().lower() for h in (reader.fieldnames or [])]
    if "email" not in headers or "completed_on" not in headers:
        raise DomainRefusalError(_("The file needs the columns email and completed_on."))
    reader.fieldnames = headers

    User = get_user_model()
    report = ImportReport(file_name=file_name[:255], sha256=sha256, dry_run=dry_run)
    rows = {r.user_id: r for r in campaign.enrolments.select_related("user", "campaign__course")}
    seen = set()
    for index, record in enumerate(reader, start=2):
        if index - 1 > IMPORT_MAX_LINES:
            raise DomainRefusalError(_("The file holds more than 10,000 lines."))
        email = (record.get("email") or "").strip()
        line = ImportLine(line=index, email=email, outcome=OUTCOME_INVALID)
        report.lines.append(line)
        completed_on = _parse_date(record.get("completed_on"))
        if completed_on is None:
            line.why = _("The completion date is missing or not a date (YYYY-MM-DD).")
            continue
        line.completed_on = completed_on
        score_text = (record.get("score") or "").strip()
        if score_text:
            try:
                line.score = int(float(score_text.replace(",", ".")))
            except ValueError:
                line.why = _("The score is not a number.")
                continue
        result = (record.get("result") or "").strip().lower()
        if result and result not in (EnrolmentStatus.COMPLETED, EnrolmentStatus.FAILED):
            line.why = _("The result is completed or failed.")
            continue
        line.result = result or None
        person = User.objects.filter(email__iexact=email).first() if email else None
        if person is None:
            line.outcome = OUTCOME_UNKNOWN_PERSON
            continue
        row = rows.get(person.pk)
        if row is None:
            line.outcome = OUTCOME_NOT_IN_AUDIENCE
            continue
        line.enrolment = row
        if not row.is_pending or person.pk in seen:
            line.outcome = OUTCOME_ALREADY_DONE
            continue
        try:
            row.check_completed_on(completed_on)
            row.check_score(line.score)
        except DomainRefusalError as exc:
            line.why = str(exc)
            continue
        seen.add(person.pk)
        line.outcome = OUTCOME_FAIL if row.outcome_for(line.score, line.result) == EnrolmentStatus.FAILED \
            else OUTCOME_COMPLETE

    if not dry_run:
        with transaction.atomic():
            for line in report.lines:
                if line.outcome in APPLIED:
                    line.enrolment.complete(
                        user, line.completed_on, line.score, channel, result=line.result,
                        import_file_name=report.file_name, import_sha256=sha256,
                    )
    return report


def record_completions(campaign, user, entries, channel=EnrolmentChannel.TRAINER):
    """Record several completions at once (the *Record completions* drawer) :
    ``entries`` is a list of ``(enrolment, completed_on, score)``. All or
    nothing : one refused row refuses the whole batch."""
    with transaction.atomic():
        for enrolment, completed_on, score in entries:
            if enrolment.campaign_id != campaign.pk:
                raise DomainRefusalError(_("This enrolment belongs to another campaign."))
            enrolment.complete(user, completed_on, score, channel)
    return len(entries)
