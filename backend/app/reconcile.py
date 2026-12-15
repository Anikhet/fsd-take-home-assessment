"""Turn parsed records into one list of meetings: match the records, then merge each match."""

from collections.abc import Iterable
from dataclasses import dataclass

from .fields import (
    REMOTE_LOCATION,
    RULES,
    Compare,
    any_conflict,
    read_calendar_fields,
    read_crm_fields,
    unusable_fields,
)
from .match import Pairing, group_duplicates, pair_records
from .models import (
    CalendarRecord,
    ConflictScope,
    CrmRecord,
    FieldState,
    Issue,
    Meeting,
    MergedField,
    Source,
    SourceRecord,
    SourceValue,
    Value,
    record_ref,
)


def reconcile(crm_records: Iterable[CrmRecord], calendar_records: Iterable[CalendarRecord]) -> list[Meeting]:
    # Sort first, so that the order of the input files cannot change the result.
    crm_records = sorted(crm_records, key=lambda record: record.id)
    events = sorted(calendar_records, key=lambda event: (event.start, event.id))

    groups = group_duplicates(events)
    pairings = pair_records(crm_records, groups)
    meetings = [build_meeting(pairing) for pairing in pairings]
    return sorted(meetings, key=lambda m: (m.date, m.fields["start"].value or "", m.id))


@dataclass(frozen=True)
class RecordFields:
    """The displayable fields of one source record."""

    source: Source
    record_id: str
    fields: dict[str, Value]
    unusable: frozenset[str]  # fields whose value the parser could not read


def build_meeting(pairing: Pairing) -> Meeting:
    crm = pairing.crm
    events = closest_first(pairing.events, crm)

    sources: list[Source] = []
    records: list[SourceRecord] = []
    readable: list[RecordFields] = []
    issues: list[Issue] = []

    if crm:
        sources.append("crm")
        records.append(SourceRecord(source="crm", record_id=crm.id, raw=crm.raw))
        readable.append(RecordFields("crm", crm.id, read_crm_fields(crm), unusable_fields("crm", crm.issues)))
        issues.extend(crm.issues)
    if events:
        sources.append("calendar")
    for event in events:
        records.append(SourceRecord(source="calendar", record_id=event.id, raw=event.raw))
        unusable = unusable_fields("calendar", event.issues)
        readable.append(RecordFields("calendar", event.id, read_calendar_fields(event), unusable))
        issues.extend(event.issues)

    fields = {name: merge_field(name, readable) for name in RULES}
    return Meeting(
        id=record_ref(records[0].source, records[0].record_id),
        date=crm.date if crm else events[0].start.date(),
        sources=sources,
        fields=fields,
        conflicts=[name for name, field in fields.items() if field.state == "conflict"],
        possible_duplicates=[event.id for event in events] if len(events) > 1 else [],
        warnings=find_warnings(fields),
        match=pairing.match,
        issues=issues,
        records=records,
    )


def closest_first(events: list[CalendarRecord], crm: CrmRecord | None) -> list[CalendarRecord]:
    """Put the event closest to the CRM time first, so that its values are the ones displayed."""
    if crm is None or crm.start is None:
        return events
    crm_start = crm.start
    return sorted(events, key=lambda event: (abs(event.start - crm_start), event.id))


def merge_field(name: str, records: list[RecordFields]) -> MergedField:
    """Keep every value of one field, choose one to display, and say whether they agree."""
    values: list[SourceValue] = []
    empty_in: list[str] = []
    unusable_in: list[str] = []
    for record in records:
        if name not in record.fields:
            continue
        value = record.fields[name]
        if value is None:
            ref = record_ref(record.source, record.record_id)
            if name in record.unusable:
                unusable_in.append(ref)
            else:
                empty_in.append(ref)
        else:
            values.append(SourceValue(source=record.source, record_id=record.record_id, value=value))

    if not values:
        return MergedField(
            value=None,
            chosen_from=[],
            state="missing",
            conflict_scope=None,
            values=[],
            empty_in=empty_in,
            unusable_in=unusable_in,
        )

    rule = RULES[name]
    state = find_state(values, rule.compare)
    if name == "attendees":
        # Duplicate events can list different people, so show everyone.
        displayed: Value = combine_lists(values)
        chosen_from = [record_ref(value.source, value.record_id) for value in values]
    else:
        chosen = rule.choose(values)
        displayed = chosen.value
        chosen_from = [record_ref(chosen.source, chosen.record_id)]

    return MergedField(
        value=displayed,
        chosen_from=chosen_from,
        state=state,
        conflict_scope=find_conflict_scope(values, rule.compare) if state == "conflict" else None,
        values=values,
        empty_in=empty_in,
        unusable_in=unusable_in,
    )


def find_state(values: list[SourceValue], compare: Compare) -> FieldState:
    """A conflict anywhere wins. Otherwise one source means "single_source", else agree or compatible."""
    if any_conflict(values, compare):
        return "conflict"
    if len({value.source for value in values}) == 1:
        return "single_source"
    first = values[0]
    if all(compare(first.value, other.value) == "same" for other in values[1:]):
        return "agree"
    return "compatible"


def find_conflict_scope(values: list[SourceValue], compare: Compare) -> ConflictScope:
    """Return "between_sources" if no CRM value fits any calendar value."""
    crm_values = [value for value in values if value.source == "crm"]
    calendar_values = [value for value in values if value.source == "calendar"]
    if not crm_values or not calendar_values:
        return "within_source"
    for crm_value in crm_values:
        for calendar_value in calendar_values:
            if compare(crm_value.value, calendar_value.value) != "conflict":
                return "within_source"
    return "between_sources"


def combine_lists(values: list[SourceValue]) -> list[str]:
    """Join the lists without repeats, in their original order."""
    combined: list[str] = []
    for value in values:
        if isinstance(value.value, list):
            combined.extend(item for item in value.value if item not in combined)
    return combined


def find_warnings(fields: dict[str, MergedField]) -> list[str]:
    """Flag a format and location that contradict each other when shown together.

    Each field is merged on its own, so the format can come from one record and the location
    from another. A physical location is not taken to mean in person, because hybrid meetings exist.
    """
    meeting_format = fields["format"].value
    location = fields["location"].value
    if not isinstance(location, str):
        return []
    remote = bool(REMOTE_LOCATION.search(location))
    if meeting_format == "virtual" and not remote:
        return [f"The format shown is virtual, but the location shown, {location}, is not a video call"]
    if meeting_format == "in-person" and remote:
        return [f"The format shown is in person, but the location shown, {location}, is a video call"]
    return []
