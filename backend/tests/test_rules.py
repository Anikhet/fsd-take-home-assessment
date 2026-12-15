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


def test_a_further_candidate_is_reported():
    events = [
        event(),
        event(event_id="CAL-2", start_time="2025-03-12T15:00:00", end_time="2025-03-12T16:00:00"),
    ]
    [matched, _] = run([crm()], events)
    assert matched.match.status == "matched"
    assert any("CAL-2 also fitted" in reason for reason in matched.match.reasons)


@pytest.mark.parametrize("crm_time", [None, "10:00"])
def test_equally_close_candidates_are_not_merged(crm_time):
    # Without a CRM time, or with events 30 minutes either side, nothing picks one event over the other.
    events = [
        event(start_time="2025-03-12T09:30:00", end_time="2025-03-12T10:00:00"),
        event(event_id="CAL-2", start_time="2025-03-12T10:30:00", end_time="2025-03-12T11:00:00"),
    ]
    meetings = run([crm(meeting_time=crm_time)], events)
    assert len(meetings) == 3
    assert {m.match.status for m in meetings} == {"ambiguous"}
    crm_meeting = next(m for m in meetings if "crm" in m.sources)
    assert crm_meeting.match.reasons[0] == "Ambiguous: CAL-1 and CAL-2 fit equally well, so none was merged"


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
        {"location": "Boston Office", "subject": "Acme plan"},  # one shared word is not enough
    ],
)
def test_without_a_client_weaker_evidence_does_not_match(changes):
    assert len(run([crm(**INTERNAL, **changes)], [event()])) == 2


def test_without_a_client_two_shared_title_words_are_enough():
    meeting = merged(crm(**INTERNAL, location="Boston Office", subject="Acme check plan"), event())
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
    assert fields["location"].empty_in == ["crm:CRM-1"]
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


def test_an_exact_copy_is_dropped_and_reported():
    [kept], [rejected] = parse_all("crm", [crm(), crm()])
    assert kept.title == "Fund Review"
    assert rejected.reason.startswith("An exact copy")


def test_different_records_with_one_id_are_all_rejected_whatever_the_order():
    for records in ([crm(), crm(subject="Other")], [crm(subject="Other"), crm()]):
        accepted, rejected = parse_all("crm", records)
        assert accepted == []
        assert [r.record_id for r in rejected] == ["CRM-1", "CRM-1"]


@pytest.mark.parametrize("time", ["2pm", "2 PM", "2:00pm", "2:00 p.m."])
def test_a_12_hour_crm_time_is_repaired_and_reported(time):
    meeting = merged(crm(meeting_time=time), event())
    assert meeting.fields["start"].values[0].value == "14:00"
    assert meeting.conflicts == ["start"]
    assert [i.field for i in meeting.issues] == ["meeting_time"]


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
    meetings = run([crm(), crm(crm_id="CRM-2", meeting_time="10:30")], [event()])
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
        assert meeting.fields["attendees"].empty_in == ["calendar:CAL-1"]
        assert meeting.issues == []


def test_an_obfuscated_email_is_repaired_and_reported():
    meeting = merged(crm(), event(attendees=["ana.oneil[at]acme.com"]))
    assert meeting.match.rule == "client_and_date"
    assert meeting.fields["attendees"].value == ["ana.oneil@acme.com"]
    assert "ana.oneil[at]acme.com" in meeting.issues[0].message


def test_a_far_apart_meeting_with_a_shared_title_word_is_one_meeting():
    meeting = merged(crm(meeting_time="15:00", location=None), event(title="Fund Review: Acme"))
    assert meeting.conflicts == ["start"]


def test_an_unrelated_same_day_meeting_with_the_client_stays_separate():
    unrelated = event(
        title="Tax Briefing",
        start_time="2025-03-12T20:00:00",
        end_time="2025-03-12T21:00:00",
        location="Zoom",
    )
    meetings = run([crm()], [unrelated])
    assert len(meetings) == 2
    crm_meeting = next(m for m in meetings if m.id == "crm:CRM-1")
    assert any(reason.startswith("Possible match: CAL-1") for reason in crm_meeting.match.reasons)


def test_a_crm_record_without_a_time_needs_a_shared_title_or_location():
    assert len(run([crm(meeting_time=None, location=None)], [event(title="Tax Briefing")])) == 2
    assert len(run([crm(meeting_time=None, location=None)], [event(title="Fund Review")])) == 1


def test_an_overlapping_invite_on_another_topic_is_not_a_duplicate():
    other = event(event_id="CAL-2", title="Golf outing", location="Country Club")
    assert len(run([], [event(), other])) == 2


def test_duplicates_do_not_chain_through_a_third_event():
    # CAL-2 duplicates CAL-1 and CAL-3, but CAL-1 and CAL-3 do not overlap.
    second = event(event_id="CAL-2", start_time="2025-03-12T10:30:00", end_time="2025-03-12T12:30:00")
    third = event(event_id="CAL-3", start_time="2025-03-12T12:00:00", end_time="2025-03-12T13:00:00")
    groups = sorted(len(m.possible_duplicates) for m in run([], [event(), second, third]))
    assert groups == [0, 2]


def test_the_date_shows_which_records_it_came_from():
    field = merged(crm(meeting_date="03-12/2025"), event()).fields["date"]
    assert (field.value, field.state) == ("2025-03-12", "agree")
    assert [v.record_id for v in field.values] == ["CRM-1", "CAL-1"]


def test_ids_shared_across_sources_never_collide():
    other_day = {"start_time": "2025-03-20T10:00:00", "end_time": "2025-03-20T11:00:00"}
    meetings = run(
        [crm(crm_id="x"), crm(crm_id="calendar:x", meeting_date="2025-03-21")],
        [event(event_id="x", **other_day)],
    )
    assert sorted(m.id for m in meetings) == ["calendar:x", "crm:calendar:x", "crm:x"]


def test_a_blank_value_names_its_source_when_ids_are_shared():
    [meeting] = run([crm(crm_id="X", location=None)], [event(event_id="X")])
    assert meeting.fields["location"].empty_in == ["crm:X"]
    assert meeting.fields["location"].chosen_from == ["calendar:X"]


def test_a_different_topic_45_minutes_apart_stays_separate():
    audit = event(
        title="Audit", start_time="2025-03-12T10:45:00", end_time="2025-03-12T11:45:00", location="Zoom"
    )
    assert len(run([crm(subject="Pricing", location="Zoom")], [audit])) == 2


def test_a_shared_video_call_location_is_not_evidence():
    later = event(
        title="Audit", start_time="2025-03-12T15:00:00", end_time="2025-03-12T16:00:00", location="Zoom"
    )
    assert len(run([crm(subject="Pricing", location="Zoom")], [later])) == 2


def test_overlapping_calls_on_different_topics_are_not_duplicates():
    first = event(title="Pricing", location="Zoom")
    second = event(event_id="CAL-2", title="Audit", location="Zoom")
    assert len(run([], [first, second])) == 2


def test_a_possible_match_without_a_crm_time_does_not_claim_the_times_differ():
    meetings = run([crm(meeting_time=None, location=None)], [event(title="Tax Briefing")])
    reasons = next(m for m in meetings if "crm" in m.sources).match.reasons
    assert "far apart" not in " ".join(reasons)
    assert any("Possible match" in reason for reason in reasons)


LATER = {"start_time": "2025-03-12T17:00:00", "end_time": "2025-03-12T18:00:00", "location": "Zoom"}


@pytest.mark.parametrize(
    "crm_title, calendar_title",
    [
        ("Budget Review", "Performance Review"),  # one common word
        ("Fee Review", "Tax Review"),
        ("Plan for Dinner", "Tax Forms for Audit"),  # "for" is a filler word
    ],
)
def test_one_common_title_word_does_not_merge_different_times(crm_title, calendar_title):
    meetings = run([crm(subject=crm_title, location=None)], [event(title=calendar_title, **LATER)])
    assert len(meetings) == 2
    assert {m.match.status for m in meetings} == {"possible_match"}


def test_the_company_in_the_calendar_title_is_strong_evidence():
    meeting = merged(crm(subject="Catch-up", location=None), event(title="Acme - Planning", **LATER))
    assert "start" in meeting.conflicts
    assert "The calendar title names the company, Acme" in meeting.match.reasons


def test_times_are_compared_to_the_minute_that_the_page_shows():
    meetings = run([crm(meeting_time="09:59:59", location=None, subject="Other")], [event(title="Kickoff")])
    assert len(meetings) == 2  # 09:59 is not 10:00, and nothing else confirms the match


def test_a_possible_match_without_a_crm_time_says_the_time_is_missing():
    meetings = run([crm(meeting_time=None, location=None)], [event(title="Tax Briefing")])
    reasons = next(m for m in meetings if "crm" in m.sources).match.reasons
    assert reasons[-1].startswith(
        "Possible match: CAL-1 has the same client and date, but the CRM has no usable start time"
    )


def test_an_unreadable_value_is_not_called_blank():
    field = merged(crm(meeting_time="25:70"), event()).fields["start"]
    assert field.unusable_in == ["crm:CRM-1"]
    assert field.empty_in == []


def test_a_virtual_format_beside_a_physical_location_is_flagged():
    meeting = merged(crm(meeting_type="Virtual", location="Zoom"), event(location="NYC Office"))
    assert (meeting.fields["format"].value, meeting.fields["location"].value) == ("virtual", "NYC Office")
    assert meeting.warnings == [
        "The format shown is virtual, but the location shown, NYC Office, is not a video call"
    ]


def test_a_record_blocked_by_another_tie_is_not_called_ambiguous():
    # CRM-1 and CRM-2 tie for CAL-1. CRM-3 also fits CAL-1, but further away, so it is not part of the tie.
    meetings = run(
        [
            crm(meeting_time="09:30"),
            crm(crm_id="CRM-2", meeting_time="10:30"),
            crm(crm_id="CRM-3", meeting_time="12:00"),
        ],
        [event()],
    )
    third = next(m for m in meetings if m.id == "crm:CRM-3")
    assert third.match.status == "unmatched"
    assert third.match.reasons == ["CAL-1 fits, but it is held back by a tie with other records"]
