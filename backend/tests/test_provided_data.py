"""Check the result for the provided files against answers worked out by hand."""

import json
import random

import pytest

from app.main import ROOT
from app.parse import parse_all
from app.reconcile import reconcile

MATCHED = {
    "CRM-1001": ["CAL-A1"],
    "CRM-1002": ["CAL-A2"],
    "CRM-1004": ["CAL-A4"],
    "CRM-1005": ["CAL-A5", "CAL-A6"],
    "CRM-1006": ["CAL-A7"],
    "CRM-1007": ["CAL-A8"],
    "CRM-1008": ["CAL-A9"],
    "CRM-1009": ["CAL-A10"],
    "CRM-1011": ["CAL-A12"],
    "CRM-1012": ["CAL-A13"],
    "CRM-1013": ["CAL-A14"],
    "CRM-1014": ["CAL-A15"],
    "CRM-1015": ["CAL-A16"],
    "CRM-1016": ["CAL-A17"],
    "CRM-1017": ["CAL-A20"],
    "CRM-1018": ["CAL-A21"],
    "CRM-1019": ["CAL-A22"],
}
CRM_ONLY = {"CRM-1003", "CRM-1010", "CRM-1020"}
CALENDAR_ONLY = {"CAL-A3", "CAL-A11", "CAL-A18", "CAL-A19"}

CONFLICTS = {
    "CRM-1002": {
        "location": ["NYC Office - 30th Floor", "Zoom - https://zoom.us/j/98765432100"],
        "format": ["in-person", "virtual"],
    },
    "CRM-1004": {"start": ["14:00", "15:00"]},
    "CRM-1005": {"start": ["11:00", "11:00", "11:30"], "end": ["12:00", "12:30"]},
    "CRM-1009": {"status": ["cancelled", "confirmed"]},
    "CRM-1016": {"start": ["13:00", "15:00"]},
}


def raw(name):
    return json.loads((ROOT / "data" / name).read_text())


def run(crm, calendar):
    crm_records, rejected_crm = parse_all("crm", crm)
    calendar_records, rejected_calendar = parse_all("calendar", calendar)
    return reconcile(crm_records, calendar_records), rejected_crm + rejected_calendar


@pytest.fixture(scope="module")
def meetings():
    result, rejected = run(raw("crm_events.json"), raw("calendar_events.json"))
    assert rejected == []
    return by_first_record(result)


def by_first_record(result):
    """Key meetings by the bare ID of their first record, such as CRM-1002, to keep the answers short."""
    return {m.records[0].record_id: m for m in result}


def test_every_meeting_has_the_expected_records(meetings):
    expected = {crm_id: [crm_id, *events] for crm_id, events in MATCHED.items()}
    expected |= {record_id: [record_id] for record_id in CRM_ONLY | CALENDAR_ONLY}
    assert {key: [r.record_id for r in m.records] for key, m in meetings.items()} == expected
    assert all(m.id == f"{m.records[0].source}:{key}" for key, m in meetings.items())


def test_every_source_record_appears_exactly_once(meetings):
    source_ids = [r["crm_id"] for r in raw("crm_events.json")]
    source_ids += [e["event_id"] for e in raw("calendar_events.json")]
    used = [r.record_id for m in meetings.values() for r in m.records]
    assert len(source_ids) == 42
    assert sorted(used) == sorted(source_ids)


def test_only_real_disagreements_are_conflicts(meetings):
    found = {
        key: {name: [v.value for v in m.fields[name].values] for name in m.conflicts}
        for key, m in meetings.items()
        if m.conflicts
    }
    assert found == CONFLICTS


def test_the_duplicated_event_conflicts_within_the_calendar(meetings):
    assert meetings["CRM-1005"].possible_duplicates == ["CAL-A5", "CAL-A6"]
    assert meetings["CRM-1005"].fields["start"].conflict_scope == "within_source"
    assert meetings["CRM-1016"].fields["start"].conflict_scope == "between_sources"


def test_duplicated_events_show_everyone_invited(meetings):
    attendees = meetings["CRM-1005"].fields["attendees"]
    assert attendees.chosen_from == ["calendar:CAL-A5", "calendar:CAL-A6"]
    assert attendees.value == [
        "james.wu@firma.com",
        "kevin.obrien@pinnaclegp.com",
        "sandra.mills@pinnaclegp.com",
    ]


def test_repairs_and_unusable_values_are_reported(meetings):
    found = {(i.record_id, i.field) for m in meetings.values() for i in m.issues}
    assert found == {
        ("CRM-1008", "meeting_date"),
        ("CAL-A4", "start_time"),
        ("CAL-A4", "end_time"),
        ("CAL-A16", "attendees"),
        ("CAL-A20", "attendees"),
    }
    assert str(meetings["CRM-1008"].date) == "2025-03-15"


def test_an_end_time_without_seconds_is_kept(meetings):
    assert meetings["CAL-A11"].fields["end"].value == "20:00"


def test_input_order_does_not_change_the_result(meetings):
    crm, calendar = raw("crm_events.json"), raw("calendar_events.json")
    for seed in range(20):
        random.Random(seed).shuffle(crm)
        random.Random(seed + 100).shuffle(calendar)
        assert by_first_record(run(crm, calendar)[0]) == meetings
