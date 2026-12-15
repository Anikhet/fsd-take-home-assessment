# Event Sync Service

Merges meetings from a CRM and a calendar into one list, and shows where each value came from and where the two sources disagree.

- **Backend:** a Python (FastAPI) service that reads both files, repairs or reports bad values, matches records of the same meeting, and serves the result as a REST API.
- **Frontend:** a React page that lists the meetings, filters them by conflict or source, and compares the sources field by field.

## Setup

Built and tested on macOS. The automated checks also pass on Linux.

You need:

- Python 3.12 or later
- Node.js 22 (22.12 or later) or 24

Start everything from the project folder:

```
python3 run.py
```

Open <http://127.0.0.1:8000>. The first run needs internet access, because it creates a virtual environment, installs dependencies, and builds the page.

- Run the linter, type checks, tests, and page build: `python3 run.py test`
- Use another port: `PORT=9000 python3 run.py`
- API: `/api/meetings` (add `?conflicts=true` to filter), `/api/meetings/{id}`, and `/api/rejected`. Docs: <http://127.0.0.1:8000/docs>

## Result

The 42 records become 24 meetings: 17 in both sources, 3 only in the CRM, and 4 only in the calendar. Five have conflicts.

To see one, select **Conflicts** and open "Portfolio Walkthrough". The table shows each source's value side by side: the CRM says NYC Office, and the calendar says Zoom.

In the API, each field keeps every source's value. This is the location of that meeting, from `/api/meetings/CRM-1002`:

```json
{
  "value": "Zoom - https://zoom.us/j/98765432100",
  "chosen_from": ["CAL-A2"],
  "state": "conflict",
  "conflict_scope": "between_sources",
  "values": [
    { "source": "crm", "record_id": "CRM-1002", "value": "NYC Office - 30th Floor" },
    { "source": "calendar", "record_id": "CAL-A2", "value": "Zoom - https://zoom.us/j/98765432100" }
  ],
  "empty_in": []
}
```

## Approach

FastAPI loads both files at startup, reconciles them in memory, and serves the API and the React page.

1. **Parse** (`backend/app/parse.py`). Repair what has one clear reading and report it. Reject what is unusable, with a reason.
2. **Match** (`backend/app/match.py`). Pair records on the same date when the client's name matches an attendee's email. If the CRM names no client, require the CRM owner among the attendees and the same start time, plus a compatible location or a shared title word.
3. **Merge** (`backend/app/reconcile.py`, with one rule for each field in `backend/app/fields.py`). Keep every source value for each field, choose one to display, and mark whether the values agree.

I used explicit rules instead of a similarity score, so that every match has a reason the user can read.

## Key decisions

| Data | Decision |
|---|---|
| `CRM-1016` is at 13:00, `CAL-A17` at 15:00 | One meeting with a conflict. The client, date, and topic match, and splitting it would hide the disagreement |
| `CAL-A4` starts at `19:00Z`, the only start time in UTC | Convert it to US Eastern. That gives 15:00 against the CRM's 14:00. `19:00Z` is 14:00 in winter time, so the export may have missed the clock change, but the data cannot settle it |
| `CAL-A5` and `CAL-A6` overlap, with the same organizer and client | One meeting, marked as a possible duplicate, with the attendees of both |
| `CRM-1009` is cancelled, but `CAL-A10` is confirmed | Show cancelled and flag the conflict. Missing a cancellation is the costlier mistake. The CRM note says that the meeting moved to 3/26, but neither file has that meeting, so none is created |
| `CRM-1013` is owned by Sarah Chen, but Priya Sharma organized `CAL-A14` | Not a conflict. The relationship owner and the calendar organizer are different roles, so both are shown |
| `CRM-1008` has the date `03-15/2025` | Read it as March 15 and report the repair |
| "Conference Room B" and "HQ - Conference Room B" | Not a conflict. One is more detailed |

When times or locations conflict, the page shows the calendar's value by default. Each value names the record it came from. Neither source records when it was last updated, so "latest wins" is not possible.

The code does not use `created_at`, but it is a hint. `CAL-A17` was created two days after its CRM record, so that meeting may have moved to 15:00.

## Assumptions and limits

- Times without an offset are US Eastern, based on the offices named in the data.
- If one client has two meetings on the same day and each source holds only one of them, they are wrongly merged and shown with a time conflict.
- A client matches only if the part of the email before the @ is their full name, such as `ana.oneil@`. `aoneil@` does not match. I did not fall back to the company's domain, because a wrong merge hides a meeting, while a missed match leaves both visible.
- Duplicates are grouped only within the calendar. CRM records have no end time to compare. If two CRM records fit one event, the second stays separate and says which record took the event.
- The internal email domain, the placeholder client "Multiple", and the ignored word "restaurant" were chosen for this data. They are constants at the top of `match.py` and `text.py`.
- A meeting's ID is its CRM ID, or its first calendar ID. It can change if the matching changes, so do not store it elsewhere.
- A meeting moved to another date in only one source appears twice.
- Users cannot correct a match, because nothing is stored.

## At larger scale

The rules work the same way on 42 records or 42,000, but nobody could check the result by eye. I would add these, in order:

1. Count the formats, blanks, and unusual values in each field before matching, so that one odd date in 10,000 stands out.
2. Store the raw records and compare only those on the same date. The code now compares every CRM record with every calendar event.
3. Have people label a sample of pairs, to measure how many matches are wrong or missed.
4. Send ambiguous matches to a person, and save their decision.
5. Watch the share of unmatched records. A sudden rise means that a source has changed.

## AI use

I used Claude Code throughout. [AI_NOTES.md](AI_NOTES.md) covers what we brainstormed, what the AI got wrong, and how the result was checked.

## Time spent

About 1 hour 30 minutes from start to finish. Claude Code wrote most of the code, while I directed and reviewed it.

- **First 30 minutes: plan and build.** Worked out what the brief asks for, studied the data for likely matching and merging problems, made a plan, and built the first version.
- **Next 50 minutes: review.** Looked for anything the AI had missed, checked edge cases, fixed bugs, and made the code easier to read.
- **Last 10 minutes: improve the frontend.** Made the page easier to read, split it into small components, and removed repeated code.
