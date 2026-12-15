"""Load both files once at startup, reconcile them, and serve the result."""

import json
import logging
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException

from .models import Meeting, RejectedRecord
from .parse import parse_all
from .reconcile import reconcile

ROOT = Path(__file__).resolve().parents[2]
log = logging.getLogger("uvicorn.error")  # the logger that uvicorn prints at startup


def load(path: Path) -> list[Any]:
    """Fail startup if a file is unusable, because a partial list would look complete."""
    try:
        records = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise RuntimeError(f"Cannot read {path}: {error}") from error
    if not isinstance(records, list):
        raise RuntimeError(f"Cannot read {path}: expected a list of records")
    return records


def create_app(data_dir: Path = ROOT / "data", page_dir: Path = ROOT / "frontend" / "dist") -> FastAPI:
    crm, rejected_crm = parse_all("crm", load(data_dir / "crm_events.json"))
    calendar, rejected_calendar = parse_all("calendar", load(data_dir / "calendar_events.json"))
    meetings = reconcile(crm, calendar)
    rejected = rejected_crm + rejected_calendar
    log.info("Built %d meetings. Rejected %d records.", len(meetings), len(rejected))
    by_id = {meeting.id: meeting for meeting in meetings}

    app = FastAPI(title="Event Sync Service")

    @app.get("/api/meetings")
    def list_meetings(conflicts: bool = False) -> list[Meeting]:
        return [m for m in meetings if m.conflicts] if conflicts else meetings

    @app.get("/api/meetings/{meeting_id}", responses={404: {"description": "No meeting has this ID"}})
    def get_meeting(meeting_id: str) -> Meeting:
        if meeting_id not in by_id:
            raise HTTPException(status_code=404, detail=f"No meeting has the ID {meeting_id}")
        return by_id[meeting_id]

    @app.get("/api/rejected")
    def list_rejected() -> list[RejectedRecord]:
        return rejected

    if page_dir.is_dir():
        app.frontend("/", directory=page_dir, fallback=None)
    return app
