"""Each rule has a case where it applies and a case where it does not."""

import pytest

from app.parse import parse_all
from app.reconcile import reconcile


def crm(**changes):
    return {
        "crm_id": "CRM-1",
        "subject": "Fund Review",
        "client_name": "Ana O'Neil",
        "client_company": "Acme",
        "relationship_owner": "Sam Roe",
        "meeting_date": "2025-03-12",
        "meeting_time": "10:00",
        "meeting_type": "In-Person",
        "location": "NYC Office",
        "notes": "",
        "status": "Confirmed",
        **changes,
    }


def event(**changes):
    return {
        "event_id": "CAL-1",
        "title": "Acme: a check-in",
        "organizer": "sam.roe@firma.com",
        "attendees": ["sam.roe@firma.com", "ana.oneil@acme.com"],
        "start_time": "2025-03-12T10:00:00",
        "end_time": "2025-03-12T11:00:00",
        "location": "NYC Office",
        "description": None,
        "is_recurring": False,
        "status": "confirmed",
        **changes,
    }


def run(crm_records, events):
    return reconcile(parse_all("crm", crm_records)[0], parse_all("calendar", events)[0])


def merged(crm_record, calendar_event):
    meetings = run([crm_record], [calendar_event])
    assert len(meetings) == 1
    return meetings[0]


@pytest.mark.parametrize(
    "start, expected",
    [
        ("2025-03-13T19:00:00Z", "15:00"),  # daylight saving time began on 9 March
        ("2025-01-13T19:00:00Z", "14:00"),
        ("2025-03-13T19:00:00", "19:00"),
    ],
)
def test_only_times_with_an_offset_are_converted(start, expected):
    [meeting] = run([], [event(start_time=start, end_time=None)])
    assert meeting.fields["start"].value == expected


def test_a_time_difference_is_a_conflict_not_a_second_meeting():
    meeting = merged(crm(), event(start_time="2025-03-12T12:00:00", end_time=None))
    assert meeting.conflicts == ["start"]
    assert meeting.fields["start"].value == "12:00"  # the calendar's time is shown


def test_the_same_client_on_another_date_is_another_meeting():
    assert len(run([crm()], [event(start_time="2025-03-13T10:00:00", end_time=None)])) == 2


def test_two_meetings_with_one_client_on_one_day_pair_by_time():
    # The IDs are crossed, so pairing in ID order would be wrong.
    later = {"start_time": "2025-03-12T15:00:00", "end_time": "2025-03-12T16:00:00"}
    meetings = run(
        [crm(), crm(crm_id="CRM-2", meeting_time="15:00")],
        [event(**later), event(event_id="CAL-2")],
    )
    assert [[r.record_id for r in m.records] for m in meetings] == [["CRM-1", "CAL-2"], ["CRM-2", "CAL-1"]]


def test_an_ambiguous_match_is_reported():
    events = [
        event(),
        event(event_id="CAL-2", start_time="2025-03-12T15:00:00", end_time="2025-03-12T16:00:00"),
    ]
    [matched, _] = run([crm(meeting_time=None)], events)
    assert any("CAL-2 also fitted" in reason for reason in matched.match.reasons)


INTERNAL = {"client_name": None, "client_company": None, "meeting_type": "Internal"}


def test_without_a_client_owner_time_and_location_match():
    assert merged(crm(**INTERNAL), event()).match.rule == "owner_and_time"


@pytest.mark.parametrize(
    "changes",
    [
        {"meeting_time": None},
        {"meeting_time": "10:30"},
        {"relationship_owner": "Someone Else"},
        {"location": "Boston Office"},  # the titles share no words either
        {"location": "Boston Office", "subject": "A catch"},  # "a" is not evidence
    ],
)
def test_without_a_client_weaker_evidence_does_not_match(changes):
    assert len(run([crm(**INTERNAL, **changes)], [event()])) == 2


def test_without_a_client_a_shared_title_word_is_enough():
    meeting = merged(crm(**INTERNAL, location="Boston Office", subject="Acme plan"), event())
    assert meeting.match.rule == "owner_and_time"


def test_a_placeholder_client_uses_the_owner_rule():
    assert merged(crm(client_name="Multiple"), event()).match.rule == "owner_and_time"


def test_overlapping_events_with_one_client_are_possible_duplicates():
    second = event(event_id="CAL-2", start_time="2025-03-12T10:30:00", end_time="2025-03-12T11:30:00")
    for events in ([event(), second], [second, event()]):
        [meeting] = run([], events)
        assert meeting.possible_duplicates == ["CAL-1", "CAL-2"]


def test_the_duplicate_closest_to_the_crm_time_is_shown():
    second = event(event_id="CAL-2", start_time="2025-03-12T10:30:00", end_time="2025-03-12T11:30:00")
    [meeting] = run([crm(meeting_time="10:30")], [event(), second])
    assert meeting.fields["start"].value == "10:30"


def test_organizer_case_does_not_hide_a_duplicate():
    [meeting] = run([], [event(), event(event_id="CAL-2", organizer="Sam.Roe@firma.com")])
    assert meeting.possible_duplicates == ["CAL-1", "CAL-2"]


@pytest.mark.parametrize(
    "changes",
    [
        {"start_time": "2025-03-12T11:00:00", "end_time": "2025-03-12T12:00:00"},  # back to back
        {"start_time": "2025-03-19T10:00:00", "end_time": "2025-03-19T11:00:00"},  # next week
        {"attendees": ["sam.roe@firma.com", "someone@else.com"]},
        {"organizer": "someone.else@firma.com"},
    ],
)
def test_other_events_are_not_duplicates(changes):
    assert len(run([], [event(), event(event_id="CAL-2", **changes)])) == 2


@pytest.mark.parametrize(
    "in_crm, in_calendar, state, shown",
    [
        ("HQ - Room B", "Room B", "compatible", "HQ - Room B"),
        ("Zoom", "Zoom - https://zoom.us/j/1", "compatible", "Zoom - https://zoom.us/j/1"),
        (
            "Zoom - https://zoom.us/j/1",
            "Zoom - https://zoom.us/j/2",
            "conflict",
            "Zoom - https://zoom.us/j/2",
        ),
        ("https://zoom.us/j/1", "Zoom: https://zoom.us/j/1", "compatible", "Zoom: https://zoom.us/j/1"),
        ("NYC Office", "Boston Office", "conflict", "Boston Office"),
        ("Conference Room A", "Conference Room B", "conflict", "Conference Room B"),
        (None, "Boston Office", "single_source", "Boston Office"),
        (None, None, "missing", None),
    ],
)
def test_location_states(in_crm, in_calendar, state, shown):
    field = merged(crm(location=in_crm), event(location=in_calendar)).fields["location"]
    assert (field.state, field.value) == (state, shown)


def test_a_blank_value_differs_from_a_field_the_source_lacks():
    fields = merged(crm(location=None), event()).fields
    assert fields["location"].empty_in == ["CRM-1"]
    assert fields["client"].empty_in == []


@pytest.mark.parametrize(
    "in_crm, in_calendar, state, shown",
    [
        ("Cancelled", "confirmed", "conflict", "cancelled"),
        ("Confirmed", "cancelled", "conflict", "cancelled"),
        ("Completed", "confirmed", "compatible", "completed"),
        ("Scheduled", "confirmed", "compatible", "confirmed"),
    ],
)
def test_status_states(in_crm, in_calendar, state, shown):
    field = merged(crm(status=in_crm), event(status=in_calendar)).fields["status"]
    assert (field.state, field.value) == (state, shown)


@pytest.mark.parametrize(
    "source, record",
    [
        ("crm", crm(meeting_date="not-a-date")),
        ("crm", crm(meeting_date="13-45/2025")),
        ("crm", crm(meeting_date=None)),
        ("crm", crm(crm_id=None)),
        ("calendar", event(start_time="2025-03-12")),
        ("calendar", event(start_time="0001-01-01T00:00:00Z")),  # cannot be converted to US Eastern
        ("calendar", "not an object"),
    ],
)
def test_unusable_records_are_rejected_with_the_raw_value(source, record):
    accepted, [rejected] = parse_all(source, [record])
    assert accepted == []
    assert rejected.raw == record and rejected.reason


def test_a_repeated_id_keeps_the_first_record_and_reports_the_second():
    [kept], [rejected] = parse_all("crm", [crm(), crm(subject="Other")])
    assert kept.title == "Fund Review"
    assert rejected.record_id == "CRM-1"


@pytest.mark.parametrize(
    "in_crm, location, state, shown",
    [
        ("In-Person", "Zoom", "conflict", "virtual"),  # agrees with the location that is shown
        ("In-Person", "Google Meet", "conflict", "virtual"),
        ("In-Person", "Phone call", "conflict", "virtual"),
        ("In-Person", "https://zoom.us/j/1", "conflict", "virtual"),
        ("In-Person", "NYC Office", "single_source", "in-person"),
        ("In-Person", "Lobby, then meet upstairs", "single_source", "in-person"),
        ("Internal", "Microsoft Teams", "compatible", "internal"),
        ("Virtual", "Zoom", "agree", "virtual"),
        ("virtual", "Zoom", "agree", "virtual"),
    ],
)
def test_format_states(in_crm, location, state, shown):
    field = merged(crm(meeting_type=in_crm), event(location=location)).fields["format"]
    assert (field.state, field.value) == (state, shown)


def test_a_record_that_lost_its_match_says_so():
    meetings = run([crm(), crm(crm_id="CRM-2")], [event()])
    [loser] = [m for m in meetings if m.match.rule == "unmatched"]
    assert loser.match.reasons == ["CAL-1 fits, but it was matched to CRM-1"]


def test_accents_do_not_prevent_a_match():
    accented = crm(client_name="José Núñez")
    assert merged(accented, event(attendees=["jose.nunez@acme.com"])).match.rule == "client_and_date"


@pytest.mark.parametrize("time", ["10:00", "10:00:00"])
def test_crm_times_may_have_seconds(time):
    meeting = merged(crm(meeting_time=time), event())
    assert meeting.fields["start"].state == "agree"


@pytest.mark.parametrize(
    "field, value",
    [
        ("is_recurring", "yes"),
        ("attendees", ""),
        ("attendees", 0),
        ("end_time", "2025-03-12T09:00:00"),  # before the start
        ("end_time", "0001-01-01T00:00:00Z"),
    ],
)
def test_unusable_calendar_values_are_reported(field, value):
    [meeting] = run([], [event(**{field: value})])
    assert [(i.field, i.raw) for i in meeting.issues] == [(field, value)]


def test_blank_attendees_are_shown_as_blank():
    for blank in (None, []):
        [meeting] = run([], [event(attendees=blank)])
        assert meeting.fields["attendees"].empty_in == ["CAL-1"]
        assert meeting.issues == []


def test_an_obfuscated_email_is_repaired_and_reported():
    meeting = merged(crm(), event(attendees=["ana.oneil[at]acme.com"]))
    assert meeting.match.rule == "client_and_date"
    assert meeting.fields["attendees"].value == ["ana.oneil@acme.com"]
    assert "ana.oneil[at]acme.com" in meeting.issues[0].message
