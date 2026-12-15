"""Decide which records describe the same meeting.

1. Group calendar events that look like duplicates of each other.
2. Find every CRM record and event group that could be the same meeting.
3. Pair them up, closest start time first. Each record is used once.

A wrong merge hides a real meeting, so a match needs strong evidence. A candidate that falls
short, or that ties with another, stays separate, and its meeting names it as a possible match.
"""

from dataclasses import dataclass, field
from datetime import datetime

from .fields import REMOTE_LOCATION, compare_locations
from .models import CalendarRecord, CrmRecord, Match, MatchStatus
from .text import letters_only, words_in

# These two values were chosen for the provided data.
INTERNAL_DOMAIN = "@firma.com"
PLACEHOLDER_CLIENTS = {"multiple"}

# English words that link other words but say nothing about a meeting's topic.
FILLER_WORDS = {"a", "an", "the", "and", "or", "of", "for", "to", "in", "on", "at", "with", "by", "re"}

EventGroup = list[CalendarRecord]


@dataclass(frozen=True)
class Candidate:
    """A CRM record and an event group that could be the same meeting."""

    crm: CrmRecord
    events: EventGroup
    match: Match
    minutes_apart: int | None  # None if the CRM has no usable start time
    weak: bool = False  # fits, but without enough evidence to merge


@dataclass(frozen=True)
class Pairing:
    """The records of one meeting. Either the CRM record or the events can be missing."""

    crm: CrmRecord | None
    events: EventGroup
    match: Match


# --- Step 1: group duplicate events ---


def group_duplicates(events: list[CalendarRecord]) -> list[EventGroup]:
    """Put an event in a group only if it duplicates every event already there.

    So if A duplicates B and B duplicates C, but A and C are unrelated, C stays out.
    """
    groups: list[EventGroup] = []
    for event in events:
        for group in groups:
            if all(is_duplicate(event, other) for other in group):
                group.append(event)
                break
        else:
            groups.append([event])
    return groups


def is_duplicate(a: CalendarRecord, b: CalendarRecord) -> bool:
    """Two events are duplicates if they overlap, share an organizer and a client, and say the same thing.

    "The same thing" means a shared title word or a compatible location,
    so two different meetings with one client at the same time stay apart.
    """
    if a.end is None or b.end is None or a.organizer is None or b.organizer is None:
        return False
    overlap = a.start < b.end and b.start < a.end
    same_organizer = a.organizer.lower() == b.organizer.lower()
    shared_clients = client_emails(a) & client_emails(b)
    same_topic = bool(title_words(a.title) & title_words(b.title)) or physical_locations_fit(
        a.location, b.location
    )
    return overlap and same_organizer and bool(shared_clients) and same_topic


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
    return Candidate(crm, events, match, minutes_apart, weak=match.rule == "unmatched")


def smallest_time_gap(crm: CrmRecord, events: EventGroup) -> int | None:
    """The gap in whole minutes, the precision that the page shows, so 09:59:59 and 10:00 differ."""
    if crm.start is None:
        return None
    gaps = [abs(to_minute(event.start) - to_minute(crm.start)) for event in events]
    return int(min(gaps).total_seconds()) // 60


def to_minute(moment: datetime) -> datetime:
    return moment.replace(second=0, microsecond=0)


def match_by_client(
    crm: CrmRecord, client: str, events: EventGroup, minutes_apart: int | None
) -> Match | None:
    """The client attends an event on the same date.

    The same start time is enough. A different or unknown time also needs strong evidence
    (see find_evidence), and the difference is then shown as a conflict. Without it, the match
    is returned as weak (rule "unmatched"), so the records stay separate but name each other.
    """
    email = find_email(client, events)
    if email is None:
        return None

    reasons = [
        f"Client {client} matches attendee {email}",
        f"Same date, {crm.date}",
        describe_gap(minutes_apart),
    ]
    if minutes_apart == 0:
        return Match(rule="client_and_date", reasons=reasons)
    evidence = find_evidence(crm, events)
    if evidence is None:
        return Match(rule="unmatched", reasons=reasons)
    return Match(rule="client_and_date", reasons=[*reasons, evidence])


def describe_gap(minutes_apart: int | None) -> str:
    if minutes_apart is None:
        return "The CRM has no usable start time"
    if minutes_apart == 0:
        return "Same start time"
    return f"Start times differ by {minutes_apart} minutes"


def match_by_owner(crm: CrmRecord, events: EventGroup, minutes_apart: int | None) -> Match | None:
    """Without a client, require the owner, the exact time, and strong evidence."""
    if crm.owner is None or minutes_apart != 0:
        return None
    email = find_email(crm.owner, events)
    if email is None:
        return None

    evidence = find_evidence(crm, events)
    if evidence is None:
        return None

    return Match(
        rule="owner_and_time",
        reasons=[f"Owner {crm.owner} matches attendee {email}", "Same date and start time", evidence],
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


def find_evidence(crm: CrmRecord, events: EventGroup) -> str | None:
    """Say what shows, beyond who and when, that these are one meeting. Return None if nothing does.

    Strong evidence is one of: the same physical room, the client's company named in the
    calendar title, or two or more shared title words. One shared word, such as "review",
    is too common to count, and so is a shared video-call location.
    """
    if any(physical_locations_fit(crm.location, event.location) for event in events):
        return "Same physical location"
    company_words = words_in(crm.company or "") - FILLER_WORDS
    for event in events:
        if company_words and company_words.issubset(title_words(event.title)):
            return f"The calendar title names the company, {crm.company}"
    for event in events:
        shared_words = title_words(crm.title) & title_words(event.title)
        if len(shared_words) >= 2:
            return f"Titles share: {', '.join(sorted(shared_words))}"
    return None


def locations_fit(a: str | None, b: str | None) -> bool:
    return a is not None and b is not None and compare_locations(a, b) != "conflict"


def physical_locations_fit(a: str | None, b: str | None) -> bool:
    """A shared room is evidence. A shared "Zoom" or "Teams" is not: most calls use one."""
    if a is None or REMOTE_LOCATION.search(a):
        return False
    return locations_fit(a, b)


def title_words(title: str | None) -> set[str]:
    return words_in(title or "") - FILLER_WORDS


# --- Step 3: pair them up ---


def pair_records(crm_records: list[CrmRecord], groups: list[EventGroup]) -> list[Pairing]:
    """Pair the closest start times first. Each record is used once.

    If two candidates for one record are equally close, the data cannot choose between them,
    so the records involved are held back and stay separate, marked as ambiguous.
    This is a greedy assignment, so it may not be the best one when many records compete.
    """
    strong, weak = find_all_candidates(crm_records, groups)
    strong.sort(key=closest_time_first)

    pairings = []
    taken = Assignments()
    for candidate in strong:
        if not taken.is_free(candidate):
            continue
        rivals = [other for other in strong if taken.is_free(other) and ties_with(candidate, other)]
        if rivals:
            taken.hold(candidate)
            for rival in rivals:
                taken.hold(rival)
            continue
        taken.pair(candidate)
        pairings.append(Pairing(candidate.crm, candidate.events, note_other_fits(candidate, strong)))

    for crm in crm_records:
        if crm.id in taken.event_for_crm:
            continue
        match = explain_no_match(
            other_source="calendar",
            is_tied=crm.id in taken.tied_crm,
            fitting=[event_id(c) for c in strong if c.crm is crm],
            partners=taken.crm_for_event,
            tied_elsewhere=taken.tied_events,
            weak=[(event_id(c), c) for c in weak if c.crm is crm],
        )
        pairings.append(Pairing(crm, [], match))

    for events in groups:
        if events[0].id in taken.crm_for_event:
            continue
        match = explain_no_match(
            other_source="CRM",
            is_tied=events[0].id in taken.tied_events,
            fitting=[c.crm.id for c in strong if c.events is events],
            partners=taken.event_for_crm,
            tied_elsewhere=taken.tied_crm,
            weak=[(c.crm.id, c) for c in weak if c.events is events],
        )
        pairings.append(Pairing(None, events, match))

    return pairings


def find_all_candidates(
    crm_records: list[CrmRecord], groups: list[EventGroup]
) -> tuple[list[Candidate], list[Candidate]]:
    """Return the candidates strong enough to merge, and the weak ones that are only possible matches."""
    strong = []
    weak = []
    for crm in crm_records:
        for events in groups:
            candidate = find_candidate(crm, events)
            if candidate is None:
                continue
            if candidate.weak:
                weak.append(candidate)
            else:
                strong.append(candidate)
    return strong, weak


@dataclass
class Assignments:
    """Which records are paired, and which are held back by a tie.

    CRM IDs and calendar IDs are kept apart, because the two sources could use the same ID.
    """

    event_for_crm: dict[str, str] = field(default_factory=dict)
    crm_for_event: dict[str, str] = field(default_factory=dict)
    tied_crm: set[str] = field(default_factory=set)
    tied_events: set[str] = field(default_factory=set)

    def is_free(self, candidate: Candidate) -> bool:
        crm_is_free = candidate.crm.id not in self.event_for_crm and candidate.crm.id not in self.tied_crm
        events_are_free = (
            event_id(candidate) not in self.crm_for_event and event_id(candidate) not in self.tied_events
        )
        return crm_is_free and events_are_free

    def pair(self, candidate: Candidate) -> None:
        self.event_for_crm[candidate.crm.id] = event_id(candidate)
        self.crm_for_event[event_id(candidate)] = candidate.crm.id

    def hold(self, candidate: Candidate) -> None:
        self.tied_crm.add(candidate.crm.id)
        self.tied_events.add(event_id(candidate))


def event_id(candidate: Candidate) -> str:
    return candidate.events[0].id


def ties_with(a: Candidate, b: Candidate) -> bool:
    """Two candidates tie if they compete for one record and are equally close in time."""
    same_crm = a.crm is b.crm
    same_events = a.events is b.events
    compete_for_crm = same_crm and not same_events
    compete_for_events = same_events and not same_crm
    return (compete_for_crm or compete_for_events) and a.minutes_apart == b.minutes_apart


def closest_time_first(candidate: Candidate) -> tuple[bool, int, str, str]:
    """Sort by time gap, with an unknown gap last. The IDs make the order repeatable."""
    gap_is_unknown = candidate.minutes_apart is None
    return (gap_is_unknown, candidate.minutes_apart or 0, candidate.crm.id, event_id(candidate))


def note_other_fits(chosen: Candidate, candidates: list[Candidate]) -> Match:
    """Add a reason if the CRM record also fitted other events, further away in time."""
    others = [event_id(c) for c in candidates if c.crm is chosen.crm and c is not chosen]
    if not others:
        return chosen.match
    reason = f"{', '.join(others)} also fitted, but further away in time"
    return chosen.match.model_copy(update={"reasons": [*chosen.match.reasons, reason]})


def explain_no_match(
    other_source: str,
    is_tied: bool,
    fitting: list[str],
    partners: dict[str, str],
    tied_elsewhere: set[str],
    weak: list[tuple[str, Candidate]],
) -> Match:
    """Say why a record stayed on its own: a tie, a fit that went elsewhere, a weak fit, or nothing.

    fitting: IDs of the other source's records that fit this one strongly.
    partners: who each of those records was paired with, if anyone.
    tied_elsewhere: the other source's records that are held back by a tie.
    weak: the other source's records that fit, but without enough evidence.
    """
    reasons = []
    if is_tied:
        tied_with = [other_id for other_id in fitting if other_id not in partners]
        reasons.append(f"Ambiguous: {' and '.join(tied_with)} fit equally well, so none was merged")
    for other_id in fitting:
        if other_id in partners:
            reasons.append(f"{other_id} fits, but it was matched to {partners[other_id]}")
        elif not is_tied and other_id in tied_elsewhere:
            reasons.append(f"{other_id} fits, but it is held back by a tie with other records")
    for other_id, candidate in weak:
        reasons.append(explain_weak(other_id, candidate))

    status: MatchStatus = "unmatched"
    if is_tied:
        status = "ambiguous"
    elif weak:
        status = "possible_match"
    if not reasons:
        reasons = [f"No {other_source} record fits"]
    return Match(rule="unmatched", status=status, reasons=reasons)


def explain_weak(other_id: str, candidate: Candidate) -> str:
    if candidate.minutes_apart is None:
        when = "the CRM has no usable start time to confirm it"
    else:
        when = f"the start times differ by {candidate.minutes_apart} minutes"
    return (
        f"Possible match: {other_id} has the same client and date, but {when}, and no shared room, "
        "company name, or two shared title words confirm it"
    )
