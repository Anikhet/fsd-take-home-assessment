"""The fields of a meeting: how to read, compare, and choose a value for each one."""

import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from itertools import combinations
from typing import Any, Literal

from .models import CalendarRecord, CrmRecord, Issue, Source, SourceValue, Value
from .text import words_in

Comparison = Literal["same", "compatible", "conflict"]
Compare = Callable[[Any, Any], Comparison]
Choose = Callable[[list[SourceValue]], SourceValue]

REMOTE_LOCATION = re.compile(
    r"\b(zoom|teams|webex|skype|google meet|meet\.google|virtual|online|phone|dial-in)\b",
    re.IGNORECASE,
)


# --- Reading: a field that a source does not have is left out. A blank field is None. ---

# The raw field behind each displayed field, so that a value the parser threw away can be told
# apart from one the source left blank.
RAW_NAMES: dict[Source, dict[str, str]] = {
    "crm": {
        "title": "subject",
        "date": "meeting_date",
        "start": "meeting_time",
        "status": "status",
        "format": "meeting_type",
        "location": "location",
        "client": "client_name",
        "company": "client_company",
        "owner": "relationship_owner",
        "notes": "notes",
    },
    "calendar": {
        "title": "title",
        "start": "start_time",
        "end": "end_time",
        "status": "status",
        "location": "location",
        "organizer": "organizer",
        "attendees": "attendees",
        "recurring": "is_recurring",
        "description": "description",
    },
}


def unusable_fields(source: Source, issues: tuple[Issue, ...]) -> frozenset[str]:
    """The displayed fields whose raw value had an issue. Those left as None were thrown away."""
    raw_with_issues = {issue.field for issue in issues}
    return frozenset(name for name, raw in RAW_NAMES[source].items() if raw in raw_with_issues)


def read_crm_fields(record: CrmRecord) -> dict[str, Value]:
    return {
        "title": record.title,
        "date": record.date.isoformat(),
        "start": f"{record.time:%H:%M}" if record.time else None,
        "status": record.status,
        "format": record.format,
        "location": record.location,
        "client": record.client,
        "company": record.company,
        "owner": record.owner,
        "notes": record.notes,
    }


def read_calendar_fields(event: CalendarRecord) -> dict[str, Value]:
    fields: dict[str, Value] = {
        "title": event.title,
        "date": event.start.date().isoformat(),
        "start": f"{event.start:%H:%M}",
        "end": format_end(event.start, event.end),
        "status": event.status,
        "location": event.location,
        "organizer": event.organizer,
        "attendees": list(event.attendees) or None,
        "recurring": event.recurring,
        "description": event.description,
    }
    # The calendar has no format field, but a location such as "Zoom" implies one.
    if event.location and REMOTE_LOCATION.search(event.location):
        fields["format"] = "virtual"
    return fields


def format_end(start: datetime, end: datetime | None) -> str | None:
    if end is None:
        return None
    if end.date() == start.date():
        return f"{end:%H:%M}"
    return f"{end:%Y-%m-%d %H:%M}"


# --- Comparing two values ---


def must_be_equal(a: Any, b: Any) -> Comparison:
    return "same" if a == b else "conflict"


def may_differ(a: Any, b: Any) -> Comparison:
    return "same" if a == b else "compatible"


def compare_locations(a: str, b: str) -> Comparison:
    """Two locations are compatible if one is a more detailed form of the other."""
    if a == b:
        return "same"
    words_a = words_in(a)
    words_b = words_in(b)
    if not words_a or not words_b:
        return "conflict"
    if words_a == words_b:
        return "same"
    if words_a.issubset(words_b) or words_b.issubset(words_a):
        return "compatible"
    return "conflict"


def compare_formats(a: str, b: str) -> Comparison:
    if a == b:
        return "same"
    if {a, b} == {"in-person", "virtual"}:
        return "conflict"
    return "compatible"


def compare_statuses(a: str, b: str) -> Comparison:
    if a == b:
        return "same"
    if "cancelled" in (a, b):
        return "conflict"
    return "compatible"


def any_conflict(values: list[SourceValue], compare: Compare) -> bool:
    return any(compare(a.value, b.value) == "conflict" for a, b in combinations(values, 2))


# --- Choosing the value to display ---
# The list is never empty. Calendar values start with the event closest to the CRM time.


def first_from(source: Source, values: list[SourceValue]) -> SourceValue:
    for value in values:
        if value.source == source:
            return value
    return values[0]


def prefer_crm(values: list[SourceValue]) -> SourceValue:
    return first_from("crm", values)


def prefer_calendar(values: list[SourceValue]) -> SourceValue:
    return first_from("calendar", values)


def choose_location(values: list[SourceValue]) -> SourceValue:
    """Show the most detailed value, or the calendar's value if they conflict."""
    best = prefer_calendar(values)
    if any_conflict(values, compare_locations):
        return best
    for value in values:
        if len(words_in(str(value.value))) > len(words_in(str(best.value))):
            best = value
    return best


def choose_format(values: list[SourceValue]) -> SourceValue:
    """In a conflict, use the calendar's format, because the calendar's location is shown too."""
    if any_conflict(values, compare_formats):
        return prefer_calendar(values)
    return prefer_crm(values)


def choose_status(values: list[SourceValue]) -> SourceValue:
    """Show a cancellation from either source, because missing one costs a wasted trip."""
    for important_status in ("cancelled", "completed"):
        for value in values:
            if value.value == important_status:
                return value
    return prefer_calendar(values)


# --- The rules, in the order that the page shows them ---


@dataclass(frozen=True)
class Rule:
    compare: Compare
    choose: Choose


RULES = {
    "title": Rule(may_differ, prefer_crm),
    "date": Rule(must_be_equal, prefer_crm),
    "start": Rule(must_be_equal, prefer_calendar),
    "end": Rule(must_be_equal, prefer_calendar),
    "status": Rule(compare_statuses, choose_status),
    "format": Rule(compare_formats, choose_format),
    "location": Rule(compare_locations, choose_location),
    "client": Rule(must_be_equal, prefer_crm),
    "company": Rule(must_be_equal, prefer_crm),
    "owner": Rule(must_be_equal, prefer_crm),
    "organizer": Rule(must_be_equal, prefer_calendar),
    "attendees": Rule(may_differ, prefer_calendar),
    "recurring": Rule(must_be_equal, prefer_calendar),
    "notes": Rule(may_differ, prefer_crm),
    "description": Rule(may_differ, prefer_calendar),
}
