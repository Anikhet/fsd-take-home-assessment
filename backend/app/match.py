"""Decide which records describe the same meeting.

1. Group calendar events that look like duplicates of each other.
2. Find every CRM record and event group that could be the same meeting.
3. Pair them up, closest start time first. Each record is used once.
"""

from dataclasses import dataclass

from .fields import compare_locations
from .models import CalendarRecord, CrmRecord, Match
from .text import letters_only, words_in

# These two values were chosen for the provided data.
INTERNAL_DOMAIN = "@firma.com"
PLACEHOLDER_CLIENTS = {"multiple"}

EventGroup = list[CalendarRecord]


@dataclass(frozen=True)
class Candidate:
    """A CRM record and an event group that could be the same meeting."""

    crm: CrmRecord
    events: EventGroup
    match: Match
    minutes_apart: int | None  # None if the CRM has no start time


@dataclass(frozen=True)
class Pairing:
    """The records of one meeting. Either the CRM record or the events can be missing."""

    crm: CrmRecord | None
    events: EventGroup
    match: Match


# --- Step 1: group duplicate events ---


def group_duplicates(events: list[CalendarRecord]) -> list[EventGroup]:
    """Put each event in a group with every event it duplicates, directly or through another event.

    When a new event duplicates events in several groups, those groups merge into one.
    So if A duplicates B and B duplicates C, all three end up together.
    """
    groups: list[EventGroup] = []
    for event in events:
        duplicates: EventGroup = []
        other_groups = []
        for group in groups:
            if any(is_duplicate(event, other) for other in group):
                duplicates.extend(group)
            else:
                other_groups.append(group)
        groups = [*other_groups, [*duplicates, event]]
    return groups


def is_duplicate(a: CalendarRecord, b: CalendarRecord) -> bool:
    """Two events are duplicates if they overlap and share an organizer and a client."""
    if a.end is None or b.end is None or a.organizer is None or b.organizer is None:
        return False
    overlap = a.start < b.end and b.start < a.end
    same_organizer = a.organizer.lower() == b.organizer.lower()
    shared_clients = client_emails(a) & client_emails(b)
    return overlap and same_organizer and bool(shared_clients)


def client_emails(event: CalendarRecord) -> set[str]:
    return {email for email in event.emails if not email.endswith(INTERNAL_DOMAIN)}


# --- Step 2: find candidates ---


def find_candidate(crm: CrmRecord, events: EventGroup) -> Candidate | None:
    if crm.date not in {event.start.date() for event in events}:
        return None

    minutes_apart = smallest_time_gap(crm, events)
    if crm.client and crm.client.lower() not in PLACEHOLDER_CLIENTS:
        match = match_by_client(crm, crm.client, events, minutes_apart)
    else:
        match = match_by_owner(crm, events, minutes_apart)

    if match is None:
        return None
    return Candidate(crm, events, match, minutes_apart)


def smallest_time_gap(crm: CrmRecord, events: EventGroup) -> int | None:
    if crm.start is None:
        return None
    gaps = [abs(event.start - crm.start) for event in events]
    return int(min(gaps).total_seconds()) // 60


def match_by_client(
    crm: CrmRecord, client: str, events: EventGroup, minutes_apart: int | None
) -> Match | None:
    """The client attends an event on the same date. A different time is a conflict, not a mismatch."""
    email = find_email(client, events)
    if email is None:
        return None

    if minutes_apart is None:
        time_reason = "The CRM has no start time"
    elif minutes_apart == 0:
        time_reason = "Same start time"
    else:
        time_reason = f"Start times differ by {minutes_apart} minutes"

    return Match(
        rule="client_and_date",
        reasons=[f"Client {client} matches attendee {email}", f"Same date, {crm.date}", time_reason],
    )


def match_by_owner(crm: CrmRecord, events: EventGroup, minutes_apart: int | None) -> Match | None:
    """Without a client, require the owner, the exact time, and a similar location or title."""
    if crm.owner is None or minutes_apart != 0:
        return None
    email = find_email(crm.owner, events)
    if email is None:
        return None

    shared_words = shared_title_words(crm, events)
    if has_compatible_location(crm, events):
        similarity = "Compatible location"
    elif shared_words:
        similarity = f"Titles share: {', '.join(sorted(shared_words))}"
    else:
        return None

    return Match(
        rule="owner_and_time",
        reasons=[f"Owner {crm.owner} matches attendee {email}", "Same date and start time", similarity],
    )


def find_email(name: str, events: EventGroup) -> str | None:
    """Find "Kevin O'Brien" among addresses such as kevin.obrien@example.com."""
    wanted = letters_only(name)
    if not wanted:
        return None
    for event in events:
        for email in event.emails:
            mailbox = email.split("@")[0]
            if letters_only(mailbox) == wanted:
                return email
    return None


def has_compatible_location(crm: CrmRecord, events: EventGroup) -> bool:
    if crm.location is None:
        return False
    for event in events:
        if event.location and compare_locations(crm.location, event.location) != "conflict":
            return True
    return False


def shared_title_words(crm: CrmRecord, events: EventGroup) -> set[str]:
    event_words: set[str] = set()
    for event in events:
        event_words |= words_in(event.title or "")
    return (words_in(crm.title or "") & event_words) - {"a"}


# --- Step 3: pair them up ---


def pair_records(crm_records: list[CrmRecord], groups: list[EventGroup]) -> list[Pairing]:
    """Pair the closest start times first.

    This is a greedy assignment, so it may not be the best one when many records compete.
    """
    candidates = []
    for crm in crm_records:
        for events in groups:
            candidate = find_candidate(crm, events)
            if candidate:
                candidates.append(candidate)
    candidates.sort(key=closest_time_first)

    pairings = []
    event_for_crm: dict[str, str] = {}
    crm_for_event: dict[str, str] = {}

    for candidate in candidates:
        crm_id = candidate.crm.id
        event_id = candidate.events[0].id
        if crm_id in event_for_crm or event_id in crm_for_event:
            continue
        event_for_crm[crm_id] = event_id
        crm_for_event[event_id] = crm_id
        match = note_ambiguity(candidate, candidates)
        pairings.append(Pairing(candidate.crm, candidate.events, match))

    for crm in crm_records:
        if crm.id not in event_for_crm:
            fitting = [c.events[0].id for c in candidates if c.crm is crm]
            pairings.append(Pairing(crm, [], explain_no_match("calendar", fitting, crm_for_event)))

    for events in groups:
        if events[0].id not in crm_for_event:
            fitting = [c.crm.id for c in candidates if c.events is events]
            pairings.append(Pairing(None, events, explain_no_match("CRM", fitting, event_for_crm)))

    return pairings


def closest_time_first(candidate: Candidate) -> tuple[bool, int, str, str]:
    """Sort by time gap, with an unknown gap last. The IDs make the order repeatable."""
    gap_is_unknown = candidate.minutes_apart is None
    return (gap_is_unknown, candidate.minutes_apart or 0, candidate.crm.id, candidate.events[0].id)


def note_ambiguity(chosen: Candidate, candidates: list[Candidate]) -> Match:
    """Add a reason if the CRM record also fitted other events."""
    others = [c.events[0].id for c in candidates if c.crm is chosen.crm and c is not chosen]
    if not others:
        return chosen.match
    reason = f"Ambiguous: {', '.join(others)} also fitted"
    return Match(rule=chosen.match.rule, reasons=[*chosen.match.reasons, reason])


def explain_no_match(other_source: str, fitting: list[str], partners: dict[str, str]) -> Match:
    """Say whether nothing fitted, or whether what fitted was matched to another record."""
    reasons = [f"{record_id} fits, but it was matched to {partners[record_id]}" for record_id in fitting]
    if not reasons:
        reasons = [f"No {other_source} record fits"]
    return Match(rule="unmatched", reasons=reasons)
