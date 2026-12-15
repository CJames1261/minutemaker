"""Build a fake Meetily database for testing minutemaker.

Everything in it is invented: the company (Northwind Outfitters), the people,
and the projects. Nothing here comes from a real meeting.

The tables match Meetily's own schema (built from its migration files at
commit 2166bc6). It only fills the tables minutemaker reads: meetings,
summary_processes, transcripts and meeting_notes. The settings, licensing and
transcript_settings tables exist but are left empty.

Usage:
    python make_sample_meetily_db.py            # writes sample_meeting_minutes.sqlite
    python make_sample_meetily_db.py out.sqlite
"""

import json
import sqlite3
import sys
import uuid
from pathlib import Path

SCHEMA = """
CREATE TABLE meetings (
    id TEXT PRIMARY KEY, title TEXT NOT NULL, created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL, folder_path TEXT);
CREATE TABLE transcripts (
    id TEXT PRIMARY KEY, meeting_id TEXT NOT NULL, transcript TEXT NOT NULL,
    timestamp TEXT NOT NULL, summary TEXT, action_items TEXT, key_points TEXT,
    audio_start_time REAL, audio_end_time REAL, duration REAL, speaker TEXT,
    FOREIGN KEY (meeting_id) REFERENCES meetings(id) ON DELETE CASCADE);
CREATE TABLE summary_processes (
    meeting_id TEXT PRIMARY KEY, status TEXT NOT NULL, created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL, error TEXT, result TEXT, start_time TEXT,
    end_time TEXT, chunk_count INTEGER DEFAULT 0, processing_time REAL DEFAULT 0.0,
    metadata TEXT, result_backup TEXT, result_backup_timestamp TEXT,
    FOREIGN KEY (meeting_id) REFERENCES meetings(id) ON DELETE CASCADE);
CREATE TABLE transcript_chunks (
    meeting_id TEXT PRIMARY KEY, meeting_name TEXT, transcript_text TEXT NOT NULL,
    model TEXT NOT NULL, model_name TEXT NOT NULL, chunk_size INTEGER, overlap INTEGER,
    created_at TEXT NOT NULL,
    FOREIGN KEY (meeting_id) REFERENCES meetings(id) ON DELETE CASCADE);
CREATE TABLE meeting_notes (
    meeting_id TEXT PRIMARY KEY NOT NULL, notes_markdown TEXT, notes_json TEXT,
    created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
    FOREIGN KEY (meeting_id) REFERENCES meetings(id) ON DELETE CASCADE);
CREATE INDEX idx_meeting_notes_meeting_id ON meeting_notes(meeting_id);
-- Present in real Meetily databases; intentionally left empty here.
CREATE TABLE settings (id TEXT PRIMARY KEY, provider TEXT NOT NULL, model TEXT NOT NULL,
    whisperModel TEXT NOT NULL);
CREATE TABLE transcript_settings (id TEXT PRIMARY KEY, provider TEXT NOT NULL, model TEXT NOT NULL);
CREATE TABLE licensing (id TEXT PRIMARY KEY);
"""

# Two meetings a week (Tuesday and Thursday), 9:00 a.m. Mountain = 16:00 UTC.
# Each meeting: title, date, Meetily AI summary (markdown), notes the owner
# typed during the meeting, and a short transcript.
MEETINGS = [
    {
        "title": "1:1 with Dana — weekly planning",
        "date": "2026-12-01",
        "summary": """# Meeting summary

## Customer portal
- A login bug was found in QA: some users get logged out right after signing in.
- Goal: fix the login bug **by our next meeting** (Alex owns it).
  - Steps: reproduce the bug, write the fix, test on staging.
- Goal: launch the new account settings page by **December 18**. Priya is designing it.

## Q1 data migration
- Goal: move customer records from the old CRM to the new warehouse by **January 29**.
  - Steps: map the fields (Alex, by Dec 11), run a test migration with 1,000 records, sign-off from Finance.
- Blocked: we need budget approval for the extra database server before the test migration can run. Dana will raise it with the VP.

## Reporting dashboard refresh
- Goal: refresh the sales dashboard with the new regions. No date yet — "sometime after the holidays".

## Other
- Alex mentioned taking PTO Dec 24 – Jan 1.
""",
        "notes": """- portal login bug -> fix by next mtg (me)
  - repro, fix, staging test
- acct settings page Dec 18, Priya designing
- migration: field mapping by Dec 11, test w/ 1k records, finance signoff, target Jan 29
- BLOCKED: db server budget -> Dana to VP
- dashboard refresh after holidays, no date
- my PTO Dec 24 - Jan 1
""",
        "transcript": [
            ("mic", "So QA found that login bug on the customer portal, people getting kicked out right after they sign in."),
            ("system", "Okay, can you have that fixed by our next meeting?"),
            ("mic", "Yes. I'll reproduce it, write the fix, and test it on staging."),
            ("system", "Great. And for the migration we really need that budget approved for the extra server. I'll take it to the VP."),
        ],
    },
    {
        "title": "1:1 with Dana — check-in",
        "date": "2026-12-03",
        "summary": """# Meeting summary

## Customer portal
- Login bug: reproduced it and the fix is written. Still needs testing on staging.
- Account settings page: design is done; build starts Monday.

## Q1 data migration
- Field mapping is about half done; still on track for **Dec 11**.
- Budget for the database server is still waiting on the VP.

## Vendor onboarding
- New project: onboard the new shipping vendor (FastFreight).
- Goal: sign the contract by **December 22**. Dana owns this.
  - Steps: legal review, security questionnaire, sign.
""",
        "notes": """- login bug: repro done, fix written, staging test left
- settings page design done, build starts Mon
- mapping ~50%, still Dec 11
- budget: still waiting on VP
- NEW: vendor onboarding FastFreight - contract by Dec 22 (Dana): legal, security q's, sign
""",
        "transcript": [
            ("mic", "I reproduced the login bug and the fix is written, I just need to test it on staging."),
            ("system", "Good. Also, new project: we're onboarding FastFreight as the shipping vendor. I want the contract signed by December 22."),
        ],
    },
    {
        "title": "1:1 with Dana — weekly planning",
        "date": "2026-12-08",
        "summary": """# Meeting summary

## Customer portal
- Login bug is **done** — tested on staging and released.
- Account settings page: build is in progress. The date **moves from December 18 to January 8** because Priya is out sick this week.

## Q1 data migration
- Field mapping will slip to **December 15**.
- Still blocked on database server budget. Dana says the VP will decide **by Friday**.

## Vendor onboarding
- Legal review is done. Security questionnaire sent to FastFreight.

## Reporting dashboard refresh
- Still no date. Will revisit **soon**.
""",
        "notes": """- login bug DONE, released
- settings page Dec 18 -> Jan 8 (Priya out sick)
- mapping slips to Dec 15
- budget decision by Friday (VP)
- vendor: legal done, security q's sent
- dashboard: revisit soon
""",
        "transcript": [
            ("mic", "The login bug is fixed, tested on staging, and it went out yesterday."),
            ("system", "Nice. Let's move the settings page to January 8 since Priya's out."),
            ("system", "The VP should decide on the server budget by Friday."),
        ],
    },
    {
        "title": "1:1 with Dana — check-in",
        "date": "2026-12-10",
        "summary": """# Meeting summary

## Q1 data migration
- Budget for the database server was **approved**. Blocker cleared.
- Next step: run the test migration with 1,000 records **by end of next week**.

## Vendor onboarding
- FastFreight returned the security questionnaire. Two answers need follow-up — Alex will review them **by our next meeting**.

## Customer portal
- New goal: add two-factor login. Target **February 12**. Owner not decided yet.
""",
        "notes": """- server budget APPROVED
- test migration (1k) by end of next week
- vendor sec questionnaire back, 2 follow-ups -> me, by next mtg
- portal: 2FA, Feb 12, owner TBD
""",
        "transcript": [
            ("system", "Good news, the VP approved the server budget."),
            ("mic", "Great, then I can run the test migration with a thousand records by end of next week."),
        ],
    },
    {
        "title": "1:1 with Dana — weekly planning",
        "date": "2026-12-15",
        "summary": """# Meeting summary

## Q1 data migration
- Field mapping is **done**.
- Test migration is scheduled; still on track for end of this week.
- Finance sign-off can't be scheduled until January — Finance is closing the year. **Needs a decision from leadership**: can we get a Finance reviewer in December, or do we accept the Jan 29 date is at risk?

## Vendor onboarding
- Security follow-ups reviewed; both resolved.
- Contract signing still on track for **December 22**.

## Customer portal
- Account settings page: build about 60% done, on track for January 8.

## Other
- Alex and Dana talked about Alex's career goals; Alex is interested in a team lead role next year.
""",
        "notes": """- mapping DONE
- test migration on track this wk
- finance signoff not until Jan -> need leadership call, Jan 29 at risk
- vendor sec follow-ups resolved, contract Dec 22 on track
- settings page ~60%, Jan 8 ok
- career chat: team lead next yr (private!)
""",
        "transcript": [
            ("mic", "Field mapping is done and the test migration is still on track for this week."),
            ("system", "The problem is Finance can't sign off until January. We'll need leadership to weigh in."),
        ],
    },
]


def iso(date: str, hhmm: str = "16:00") -> str:
    return f"{date}T{hhmm}:00+00:00"


def build(path: Path) -> None:
    if path.exists():
        path.unlink()
    con = sqlite3.connect(path)
    con.executescript(SCHEMA)
    ns = uuid.UUID("6b1f0c1e-0000-4000-8000-000000000000")  # stable ids across runs
    for m in MEETINGS:
        mid = f"meeting-{uuid.uuid5(ns, m['date'])}"
        start, end = iso(m["date"], "16:00"), iso(m["date"], "16:30")
        con.execute(
            "INSERT INTO meetings (id, title, created_at, updated_at, folder_path) VALUES (?,?,?,?,NULL)",
            (mid, m["title"], start, end),
        )
        result = json.dumps({"markdown": m["summary"], "summary_json": []})
        con.execute(
            """INSERT INTO summary_processes
               (meeting_id, status, created_at, updated_at, result, start_time, end_time, chunk_count, processing_time)
               VALUES (?, 'completed', ?, ?, ?, ?, ?, 1, 12.5)""",
            (mid, end, end, result, end, end),
        )
        con.execute(
            "INSERT INTO meeting_notes (meeting_id, notes_markdown, notes_json, created_at, updated_at) VALUES (?,?,NULL,?,?)",
            (mid, m["notes"], start, end),
        )
        t = 0.0
        for i, (speaker, text) in enumerate(m["transcript"]):
            dur = max(3.0, len(text) / 15)
            con.execute(
                """INSERT INTO transcripts
                   (id, meeting_id, transcript, timestamp, audio_start_time, audio_end_time, duration, speaker)
                   VALUES (?,?,?,?,?,?,?,?)""",
                (f"{mid}-t{i}", mid, text, start, t, t + dur, dur, speaker),
            )
            t += dur + 1
    con.commit()
    con.close()


if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).with_name("sample_meeting_minutes.sqlite")
    build(out)
    print(f"Wrote {out} with {len(MEETINGS)} fake meetings.")
