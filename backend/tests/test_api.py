import json
import shutil

import pytest
from fastapi.testclient import TestClient

from app.main import ROOT, create_app


@pytest.fixture(scope="module")
def client():
    return TestClient(create_app())


def test_lists_meetings_in_order(client):
    meetings = client.get("/api/meetings").json()
    assert len(meetings) == 24
    order = [(m["date"], m["fields"]["start"]["value"]) for m in meetings]
    assert order == sorted(order)


def test_filters_to_conflicts(client):
    ids = {m["id"] for m in client.get("/api/meetings?conflicts=true").json()}
    assert ids == {"crm:CRM-1002", "crm:CRM-1004", "crm:CRM-1005", "crm:CRM-1009", "crm:CRM-1016"}


def test_shows_which_record_supplied_each_value(client):
    location = client.get("/api/meetings/crm:CRM-1002").json()["fields"]["location"]
    assert location["chosen_from"] == ["calendar:CAL-A2"]
    assert [(v["record_id"], v["source"]) for v in location["values"]] == [
        ("CRM-1002", "crm"),
        ("CAL-A2", "calendar"),
    ]


def test_unknown_meeting_is_404(client):
    assert client.get("/api/meetings/nope").status_code == 404


def test_rejected_records_are_visible(tmp_path):
    shutil.copy(ROOT / "data" / "calendar_events.json", tmp_path)
    (tmp_path / "crm_events.json").write_text(json.dumps([{"crm_id": "CRM-9", "meeting_date": "soon"}]))
    [rejected] = TestClient(create_app(tmp_path)).get("/api/rejected").json()
    assert rejected["record_id"] == "CRM-9"
    assert "soon" in rejected["reason"]


def test_a_missing_file_stops_startup_and_is_named(tmp_path):
    with pytest.raises(RuntimeError, match="crm_events.json"):
        create_app(tmp_path)


def test_the_page_never_hides_an_unknown_api_path(tmp_path):
    (tmp_path / "index.html").write_text("the page")
    client = TestClient(create_app(page_dir=tmp_path))
    assert client.get("/").text == "the page"
    assert client.get("/api/typo", headers={"Accept": "text/html"}).status_code == 404
