"""Turn raw JSON records into typed records.

This is the only module that deals with malformed input. Each record is accepted,
accepted with issues, or rejected with a reason. Nothing is dropped silently.
"""

import re
from datetime import date, datetime, time
from typing import Any
from zoneinfo import ZoneInfo

from .models import CalendarRecord, CrmRecord, Issue, RawRecord, RejectedRecord, Source

# Assumption: times without an offset are in this timezone. See the README.
BUSINESS_TIMEZONE = ZoneInfo("America/New_York")

EMAIL = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")
MONTH_FIRST_DATE = re.compile(r"^(\d{2})-(\d{2})/(\d{4})$")

ID_FIELDS: dict[Source, str] = {"crm": "crm_id", "calendar": "event_id"}
CRM_FORMATS = {"in-person", "virtual", "internal"}
STATUSES = {"tentative", "scheduled", "confirmed", "completed", "cancelled"}


class Unusable(ValueError):
    """The record lacks something that reconciliation cannot do without."""


class Reader:
    """Reads fields from one raw record and collects issues along the way."""

    def __init__(self, raw: RawRecord, id_field: str):
        self.raw = raw
        self.issues: list[Issue] = []
        record_id = raw.get(id_field)
        if not isinstance(record_id, str) or not record_id.strip():
            raise Unusable(f"{id_field} is missing or is not text")
        self.id = record_id.strip()

    def note(self, field: str, message: str) -> None:
        self.issues.append(Issue(record_id=self.id, field=field, raw=self.raw.get(field), message=message))

    def text(self, field: str) -> str | None:
        value = self.raw.get(field)
        if value is None:
            return None
        if not isinstance(value, str):
            self.note(field, "Expected text, so the value was ignored.")
            return None
        return value.strip() or None

    def choice(self, field: str, allowed: set[str]) -> str | None:
        value = self.text(field)
        if value is None:
            return None
        if value.lower() not in allowed:
            self.note(field, "Unknown value, so it was ignored.")
            return None
        return value.lower()


def parse_crm(raw: RawRecord) -> CrmRecord:
    read = Reader(raw, ID_FIELDS["crm"])
    return CrmRecord(
        id=read.id,
        title=read.text("subject"),
        client=read.text("client_name"),
        company=read.text("client_company"),
        owner=read.text("relationship_owner"),
        date=read_crm_date(read),
        time=read_crm_time(read),
        format=read.choice("meeting_type", CRM_FORMATS),
        location=read.text("location"),
        notes=read.text("notes"),
        status=read.choice("status", STATUSES),
        issues=tuple(read.issues),
        raw=raw,
    )


def read_crm_date(read: Reader) -> date:
    text = read.text("meeting_date")
    if text is None:
        raise Unusable("meeting_date is missing or is not text")
    iso_text = MONTH_FIRST_DATE.sub(r"\3-\1-\2", text)
    try:
        parsed = datetime.strptime(iso_text, "%Y-%m-%d").date()
    except ValueError:
        raise Unusable(f"meeting_date {text!r} is not a date") from None
    if iso_text != text:
        read.note("meeting_date", f"Malformed date, read month first as {parsed}.")
    return parsed


def read_crm_time(read: Reader) -> time | None:
    text = read.text("meeting_time")
    if text is None:
        return None
    for layout in ("%H:%M", "%H:%M:%S"):
        try:
            return datetime.strptime(text, layout).time()
        except ValueError:
            continue
    # A 12-hour time such as "2pm" or "2:30 PM" has one clear reading, so repair it and report it.
    compact = text.replace(" ", "").replace(".", "").upper()
    for layout in ("%I%p", "%I:%M%p"):
        try:
            parsed = datetime.strptime(compact, layout).time()
        except ValueError:
            continue
        read.note("meeting_time", f"12-hour time, read as {parsed:%H:%M}.")
        return parsed
    read.note("meeting_time", "Not a valid time, so the value was ignored.")
    return None


def parse_calendar(raw: RawRecord) -> CalendarRecord:
    read = Reader(raw, ID_FIELDS["calendar"])
    start = read_date_and_time(read, "start_time")
    if start is None:
        raise Unusable("start_time is missing or is not a date and time")
    end = read_date_and_time(read, "end_time")
    if end is not None and end < start:
        read.note("end_time", "The end is before the start, so the value was ignored.")
        end = None
    attendees = read_attendees(read)
    recurring = raw.get("is_recurring")
    if recurring is not None and not isinstance(recurring, bool):
        read.note("is_recurring", "Expected true or false, so the value was ignored.")
        recurring = None
    return CalendarRecord(
        id=read.id,
        title=read.text("title"),
        organizer=read.text("organizer"),
        attendees=attendees,
        emails=tuple(a.lower() for a in attendees if EMAIL.fullmatch(a)),
        start=start,
        end=end,
        location=read.text("location"),
        description=read.text("description"),
        recurring=recurring,
        status=read.choice("status", STATUSES),
        issues=tuple(read.issues),
        raw=raw,
    )


def read_date_and_time(read: Reader, field: str) -> datetime | None:
    """Read a date and time, with or without seconds or an offset."""
    text = read.text(field)
    if text is None:
        return None
    try:
        if "T" not in text:  # fromisoformat also accepts a date with no time
            raise ValueError("no time part")
        parsed = datetime.fromisoformat(text)
        if parsed.tzinfo is None:
            return parsed
        local = parsed.astimezone(BUSINESS_TIMEZONE)
    except (ValueError, OverflowError):  # converting a date in year 1 or 9999 can overflow
        read.note(field, "Not a valid date and time, so the value was ignored.")
        return None
    read.note(field, f"Has a UTC offset, converted to {local:%H:%M %Z}.")
    return local.replace(tzinfo=None)


def read_attendees(read: Reader) -> tuple[str, ...]:
    value = read.raw.get("attendees")
    if value is None:
        return ()
    if not isinstance(value, list):
        read.note("attendees", "Expected a list, so the value was ignored.")
        return ()
    attendees = []
    for entry in value:
        text = str(entry).strip()
        repaired = text.replace("[at]", "@")
        if not EMAIL.fullmatch(repaired):
            read.note("attendees", f"{text!r} is not an email address, so it was not used for matching.")
        elif repaired != text:
            read.note("attendees", f"{text!r} was read as {repaired}.")
            text = repaired
        attendees.append(text)
    return tuple(attendees)


def parse_all(source: Source, raw_records: list[Any]) -> tuple[list[Any], list[RejectedRecord]]:
    """Return the usable records, and the rejected ones with a reason.

    If records share an ID, an exact copy is dropped and reported. Records that differ are all
    rejected, because nothing says which is right, and keeping the first would let file order decide.
    """
    by_id: dict[str, list[CrmRecord | CalendarRecord]] = {}
    rejected: list[RejectedRecord] = []
    for raw in raw_records:
        try:
            record = parse_one(source, raw)
            by_id.setdefault(record.id, []).append(record)
        except Unusable as error:
            rejected.append(reject(source, raw, reason=str(error)))

    accepted: list[CrmRecord | CalendarRecord] = []
    for record_id, records in by_id.items():
        first, *others = records
        if all(other.raw == first.raw for other in others):
            accepted.append(first)
            for copy in others:
                rejected.append(
                    reject(source, copy.raw, f"An exact copy of another record with the ID {record_id}")
                )
        else:
            reason = f"{len(records)} different records use the ID {record_id}, so none can be trusted"
            for record in records:
                rejected.append(reject(source, record.raw, reason))
    return accepted, rejected


def parse_one(source: Source, raw: Any) -> CrmRecord | CalendarRecord:
    if not isinstance(raw, dict):
        raise Unusable("the record is not an object")
    if source == "crm":
        return parse_crm(raw)
    return parse_calendar(raw)


def reject(source: Source, raw: Any, reason: str) -> RejectedRecord:
    record_id = raw.get(ID_FIELDS[source]) if isinstance(raw, dict) else None
    return RejectedRecord(
        source=source,
        record_id=None if record_id is None else str(record_id),
        reason=reason,
        raw=raw,
    )
