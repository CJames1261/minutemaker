# Sample data

`make_sample_meetily_db.py` builds a fake Meetily database with five made-up
meetings (Dec 1–15, 2026) between "Alex" and their manager "Dana" at an
invented company. Use it to try minutemaker without recording real meetings.

```powershell
python samples\make_sample_meetily_db.py
```

It writes `samples\sample_meeting_minutes.sqlite` (gitignored). Point
minutemaker at it in `config.toml`:

```toml
[meetily]
db_path = "samples/sample_meeting_minutes.sqlite"
```

What the meetings cover, so you can check minutemaker's output:

| Case | Where |
|---|---|
| Goal with subgoals and "by our next meeting" deadline | Customer portal login bug (Dec 1) |
| Subgoal progress, then goal marked done | Login bug (Dec 3, Dec 8) |
| Date moved (Dec 18 → Jan 8) | Account settings page (Dec 8) |
| Blocker needing leadership, later cleared | Database server budget (Dec 1 → Dec 10) |
| New project added mid-way | Vendor onboarding (Dec 3) |
| Vague deadline that must stay "No date set" | Reporting dashboard refresh ("soon") |
| Goal with no owner yet | Two-factor login (Dec 10) |
| "End of next week" relative date | Test migration (Dec 10) |
| New leadership decision needed | Finance sign-off (Dec 15) |
| Personal items that must stay private | PTO (Dec 1), career chat (Dec 15) |

Everything in this data is invented.
