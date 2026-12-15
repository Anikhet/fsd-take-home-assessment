"""Data shapes shared by the parsers, the reconciler, and the API."""

from dataclasses import dataclass
from datetime import date, datetime, time
from typing import Any, Literal

from pydantic import BaseModel

Source = Literal["crm", "calendar"]
RawRecord = dict[str, Any]
Value = str | bool | list[str] | None


class Issue(BaseModel):
    """Something the parser repaired, converted, or could not use."""

    record_id: str
    field: str
    raw: Any
    message: str


class RejectedRecord(BaseModel):
    source: Source
    record_id: str | None
    reason: str
    raw: Any


@dataclass(frozen=True)
class CrmRecord:
    id: str
    title: str | None
    client: str | None
    company: str | None
    owner: str | None
    date: date
    time: time | None
    format: str | None
    location: str | None
    notes: str | None
    status: str | None
    issues: tuple[Issue, ...]
    raw: RawRecord

    @property
    def start(self) -> datetime | None:
        return datetime.combine(self.date, self.time) if self.time else None


@dataclass(frozen=True)
class CalendarRecord:
    """Start and end are wall-clock times in the business timezone."""

    id: str
    title: str | None
    organizer: str | None
    attendees: tuple[str, ...]  # every entry, including those that are not addresses
    emails: tuple[str, ...]  # only the entries that are valid addresses
    start: datetime
    end: datetime | None
    location: str | None
    description: str | None
    recurring: bool | None
    status: str | None
    issues: tuple[Issue, ...]
    raw: RawRecord


def record_ref(source: Source, record_id: str) -> str:
    """Name a record by its source and ID, such as "crm:CRM-1002".

    The two sources choose IDs independently, so a bare ID could name a record in each.
    """
    return f"{source}:{record_id}"


class SourceValue(BaseModel):
    source: Source
    record_id: str
    value: Value


FieldState = Literal["agree", "compatible", "conflict", "single_source", "missing"]
ConflictScope = Literal["between_sources", "within_source"]


class MergedField(BaseModel):
    value: Value  # the value to display
    chosen_from: list[str]  # the records that supplied it, as record_ref values
    state: FieldState
    # "within_source" means the sources can agree, but one source disagrees with itself.
    conflict_scope: ConflictScope | None
    values: list[SourceValue]
    empty_in: list[str]  # records that have this field but left it blank, as record_ref values
    unusable_in: list[str]  # records whose value for this field could not be read, as record_ref values


MatchStatus = Literal["matched", "ambiguous", "possible_match", "unmatched"]


class Match(BaseModel):
    """How a meeting's records were matched.

    status: "matched" when the records were merged. "ambiguous" when two candidates fitted
    equally well, so neither was merged. "possible_match" when a candidate fitted, but without
    enough evidence to merge. "unmatched" when nothing fitted.
    """

    rule: Literal["client_and_date", "owner_and_time", "unmatched"]
    status: MatchStatus = "matched"
    reasons: list[str]


class SourceRecord(BaseModel):
    source: Source
    record_id: str
    raw: RawRecord


class Meeting(BaseModel):
    id: str  # the CRM ID, or the first calendar ID, so it can change if the matching changes
    date: date
    sources: list[Source]
    fields: dict[str, MergedField]
    conflicts: list[str]  # names of the fields in conflict
    possible_duplicates: list[str]  # calendar records grouped as one meeting
    warnings: list[str]  # values shown together that contradict each other
    match: Match
    issues: list[Issue]
    records: list[SourceRecord]
