# AI notes

I used Claude Code throughout. It analysed the data and wrote most of the code, tests, and documents. I chose the stack, questioned the approach, gave it review findings to fix, and had the code simplified.

## What we brainstormed

**How do we know that two records are the same meeting?** Claude tried simple rules on the real files before writing the application. Each one gave a wrong answer:

| Idea | Why we dropped it |
|---|---|
| Match if the times are within 60 minutes | Splits `CRM-1016` (13:00) and `CAL-A17` (15:00) into two meetings and hides the conflict |
| Match on owner and date | `CRM-1007` has no time, so it also fits the weekly team sync |
| Convert UTC times with a fixed UTC-5 offset | Makes `CRM-1004` and `CAL-A4` agree, because it ignores daylight saving time |

So we match on client and date. A time difference is shown as a conflict when there is strong evidence that it is the same meeting. Records without a client need stronger evidence.

**Which source is right when they disagree?** The data cannot say. The app keeps both values, shows one by default, and marks the conflict.

**What if there are thousands of records, and nobody can read them all?** We cannot predict every edge case. Instead, the code must not guess silently:

- Every record ends up in a meeting or on the rejected list. A test checks this.
- A value that the code does not recognize is reported, not guessed.
- Every match lists its reasons.

The README covers what I would add at that scale.

**Which stack?** Claude proposed one Node process with no framework. I chose FastAPI and React, to keep the data logic separate from the page.

## What the AI got wrong

- **A page that contradicted itself.** `CRM-1002` showed "in person" beside a Zoom location. Every test passed. Looking at the page exposed it.
- **Two different Zoom links counted as the same place.** Someone could have joined the wrong call.
- **"Conference Room A" matched "Conference Room B".** The rule ignored the word "a".
- **One extreme date stopped the app from starting.** It is now reported like any other bad value.
- **Matches that were too loose.** Independent reviews changed the data on purpose and found unrelated meetings that still merged: 10 hours apart, a different topic 45 minutes away, or one common word like "review". Every test on the provided data had passed. Matching now needs strong evidence when times differ, and ties are never merged.

Each of these now has a test.

## How the result was checked

- Claude wrote the expected matches and conflicts in the tests from the data, not from the app's output. I checked them against the files.
- A separate AI agent matched the records before it saw the code, and reached the same 24 meetings.
- We broke rules on purpose to confirm that the tests fail, and added a test for each rule that nothing protected.
- The app was run from a fresh clone and checked in a browser on macOS.
