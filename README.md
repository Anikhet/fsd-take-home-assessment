# Event Sync Service

This service combines a sales team's CRM and calendar records into one meeting list. For every meeting, you can see which source each value came from and where the two disagree.

The backend is Python with FastAPI. The frontend is React.

## How to run it

You need Python 3.12 or later, and Node.js 22 (22.12 or later) or 24. From the project folder, run:

```
python3 run.py
```

Then open <http://127.0.0.1:8000>. The first run needs internet access, because it creates a virtual environment, installs the dependencies, and builds the page. Press Ctrl+C to stop.

| To do this | Use |
|---|---|
| Run the linter, type checks, tests, and page build | `python3 run.py test` |
| Use another port | `PORT=9000 python3 run.py` |
| Browse the API | <http://127.0.0.1:8000/docs> |

The API has three endpoints: `/api/meetings` (add `?conflicts=true` to see only conflicts), `/api/meetings/{id}`, and `/api/rejected`.

I built this on macOS. The automated checks also pass on Linux.

## What you will see

The 42 records become 24 meetings: 17 in both sources, 3 only in the CRM, and 4 only in the calendar. Five have conflicts:

| Meeting | Records | CRM says | Calendar says | Page shows |
|---|---|---|---|---|
| Portfolio Walkthrough | `CRM-1002`, `CAL-A2` | In person, NYC Office | Zoom | Zoom |
| Due Diligence Review | `CRM-1004`, `CAL-A4` | 14:00 | 15:00, converted from UTC | 15:00 |
| Investor Update | `CRM-1005`, `CAL-A5`, `CAL-A6` | 11:00 | 11:00 to 12:00, and 11:30 to 12:30 | 11:00 to 12:00 |
| Board Prep Session | `CRM-1009`, `CAL-A10` | Cancelled | Confirmed | Cancelled |
| ESG Compliance Discussion | `CRM-1016`, `CAL-A17` | 13:00 | 15:00 | 15:00 |

In four of these, the CRM and the calendar disagree. In the Investor Update, two calendar invites that look like the same meeting disagree with each other.

Select **Conflicts** on the page, then open any meeting to compare its sources side by side.

To see the same thing in the API, open `/api/meetings/crm:CRM-1002`. Each field has the value shown (`value`), the record it came from (`chosen_from`), what every source said (`values`), and whether they agree (`state`).

## My approach

The data is small, so the service reads both files at startup and keeps the result in memory. There is no database. It works in three steps:

1. Parse ([parse.py](backend/app/parse.py)). Fix a bad value only if it has one sensible reading, and report the fix. Reject a record that cannot be used, and say why.
2. Match ([match.py](backend/app/match.py)). Decide which records are the same meeting.
3. Merge ([reconcile.py](backend/app/reconcile.py)). Keep every source's value, pick one to show, and mark any conflict. Each field has its own rule for comparing and choosing, in [fields.py](backend/app/fields.py). If one value is only more detailed, such as "HQ - Conference Room B" and "Conference Room B", the page marks it Compatible, not Conflict.

Matching is the hard part, because the sources share no ID. I start with the client and the date. "Kevin O'Brien" in the CRM matches `kevin.obrien@pinnaclegp.com` in the calendar.

- If the start times are the same, that is enough.
- If the times differ, or the CRM has no time, the records also need the same room, the company name in the calendar title, or two title words in common. One common word like "review" is not enough, and neither is a shared "Zoom".
- If the CRM names no client, as with internal meetings, the owner must be an attendee, the start time must be the same, and the records need that same extra evidence.

If the client matches but the other evidence is too weak, the records stay separate and the page marks them **Possible match**. If two matches are equally good, neither is merged and the page marks them **Ambiguous match**. A wrong merge hides a real meeting, but a missed match leaves both records visible.

I used explicit rules instead of a similarity score, so every match can list its reasons on the page.

## Key decisions

When times or locations conflict, the page shows the calendar's value. That is only a default. Neither source says when a record was last updated, so I could not use the latest value.

A cancellation in either source wins. The CRM says Board Prep (`CRM-1009`) was cancelled while the calendar (`CAL-A10`) still says confirmed, and turning up to a cancelled meeting is the worse mistake. The CRM note says it moved to 3/26, but neither file has that meeting, so I did not create one.

The two ESG records, `CRM-1016` and `CAL-A17`, are two hours apart, and I still treat them as one meeting. The client and date match, and both titles contain "ESG" and "Compliance". With one fewer word in common, the records would stay separate as a possible match. The calendar event was created two days after the CRM record, so the meeting may have moved to 15:00. The code does not use `created_at`, so that is only a hint.

`CAL-A4` is the only event with a start time in UTC. `19:00Z` is 15:00 in New York on that date, but the CRM (`CRM-1004`) says 14:00. The export may have missed the clock change four days earlier. I cannot prove that, so the page shows a conflict.

`CAL-A5` and `CAL-A6` are two overlapping Pinnacle invites with the same organizer and client. I show one meeting with everyone from both invites, marked as a possible duplicate. The page shows 11:00 because that matches the CRM. Their titles share "Pinnacle" and "Update". Two overlapping invites with no title word or physical location in common would stay separate.

Other decisions:

| Data | What I did |
|---|---|
| `CRM-1008` has the date `03-15/2025` | Read it as March 15 and reported the fix |
| `raj.patel[at]atlasvc.com` in `CAL-A16` | Read `[at]` as `@` and reported the fix |
| `CRM-1013` has a different owner from the organizer of `CAL-A14` | No conflict, because they are different roles. Both are shown |
| "Weekly Team Sync" appears on two dates (`CAL-A3`, `CAL-A18`) | Two meetings. `is_recurring` is shown, but not used to match or expand the series |

## Assumptions and limits

- I assumed that times without a time zone are US Eastern, because the offices in the data are in New York, Boston, and DC.
- Two different meetings with one client on the same day can be merged by mistake if they fit the rules above. For example, an equal start time is enough, even if the titles differ.
- A client matches only if their email uses their full name. `ana.oneil@` matches Ana O'Neil, but `aoneil@` does not. I did not fall back to the company's email domain, because several clients can work at the same company.
- Duplicates are grouped only within the calendar, because CRM records have no end time to compare. If two CRM records fit one event, the second stays separate and says which record took the event.
- The format and the location can come from different records. If they contradict each other, the meeting shows a warning.
- A meeting that moved to another date in only one source appears twice.
- A few values were chosen for this data, such as the internal domain `@firma.com`, the placeholder client "Multiple", and the ignored word "restaurant". They are constants at the top of `match.py` and `text.py`.

## What I would do next

With 42 records, I can check every result by eye. With thousands, nobody can. Every record already ends up in a meeting or on the rejected list, and every match lists its reasons. That shows what the code decided, not how often it is right. At that size I would:

1. Count the formats, blanks, and unusual values in each field before matching, so one odd date in 10,000 stands out.
2. Store the raw records, and compare only those on the same date. The code now compares every CRM record with every calendar event.
3. Have people label a sample of pairs, to measure how many matches are wrong or missed.
4. Let a user settle unclear matches, and save the answer. Nothing is saved today.
5. Watch the share of unmatched records. A sudden rise means a source has changed.

Before any of that, I would ask the team which source they trust for times, and whether the UTC export has a clock-change bug.

## AI use

I used Claude Code throughout, and it wrote most of the code. I also had Codex and separate Claude Code sessions review the work, and they found matching rules that were too loose. [AI_NOTES.md](AI_NOTES.md) covers what we brainstormed, what it got wrong, and how the result was checked.

## Time spent

About 2 hours of my time, directing and reviewing the work:

- 30 min: studying the brief and the data, planning, and building the first version
- 50 min: checking edge cases, fixing bugs the AI missed, and simplifying the code
- 10 min: making the page easier to read
- 20 min: fixing what the AI reviews found, mostly matches that were too loose
- 10 min: writing this README
