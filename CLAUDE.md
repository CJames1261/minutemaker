# CLAUDE.md — minutemaker

Instructions for Claude Code when working in this repository. Read this whole file before making changes.

## What this project is

**minutemaker** turns meeting notes recorded by [Meetily](https://github.com/Zackriya-Solutions/meetily) (an open-source, local AI meeting note-taker) into a goal tracker that stakeholders and leadership can view.

The owner has two recurring weekly meetings with their manager where they set plans, goals, and due dates for projects. Leadership above the manager wants visibility into those projects and dates without attending the meetings. minutemaker closes that gap:

```
Meetily (records + summarizes locally)
        │  reads its local SQLite database (read-only)
        ▼
minutemaker extract   → Claude (Haiku) pulls out projects, goals, owners, due dates, status
        │
        ▼
goals.json (local source of truth, merged across meetings)
        │  owner reviews changes (dry run by default)
        ▼
minutemaker publish   → Google Sheet  → (optional) Looker Studio dashboard
        │
        ▼
minutemaker dashboard → stakeholder dashboard (single self-contained HTML page) for leadership
```

### How work is organized (the data model)

Everything minutemaker tracks has three levels, and every screen and output uses them:

- **Project** — e.g. "Customer portal"
  - **Goal** — e.g. "Fix the login bug found in testing", owner, due date, status
    - **Subgoal** — the smaller steps under a goal, e.g. "Reproduce the bug", "Write the fix", "Test on staging", each with its own owner, due date and status

A goal's progress is the share of its subgoals that are done (or its own status if it has none). A project's progress rolls up from its goals.

**Relative deadlines.** Meetings often set dates like "by our next meeting" or "by end of next week". These are real commitments, not guesses, so they get a date — but only by a stated rule:
- The owner's meeting schedule lives in `config.toml` (e.g. `meeting_days = ["Tuesday", "Thursday"]`). "By our next meeting" resolves to the next scheduled meeting after the meeting where it was said.
- Plain relative phrases ("by Friday", "end of next week") resolve from the meeting date.
- Always keep the original wording in `due_text` (e.g. "by our next meeting") and show it next to the date, so readers can see where the date came from.
- If a phrase is vague ("soon", "when we can") or no schedule is configured, `due_date` stays `null` and `due_text` keeps the words.

The repo is **public and meant for other people to download and use**, so everything must be configurable, documented, and free of the owner's personal data.

## Tech stack (decided — don't swap without asking)

- **Python 3.11+**, packaged with `pyproject.toml` (installable with `pip install -e .`)
- **CLI:** `typer` — entry point `minutemaker`
- **Meetily access:** Python's built-in `sqlite3`, opened **read-only** (`file:...?mode=ro` URI)
- **LLM:** `anthropic` SDK. Default model `claude-haiku-5-5`; configurable (e.g. `claude-sonnet-5-5`). Optional local backend via Ollama for users who can't send notes to a cloud API.
- **Validation:** `pydantic` models for every LLM output
- **Google Sheets:** `gspread` + `google-auth` with a service account
- **Config:** `config.toml` for settings, `.env` for secrets (`python-dotenv`)
- **Dashboard:** `jinja2` renders one self-contained HTML file (inline CSS and vanilla JS, no external scripts, fonts, or CDNs)
- **Quality:** `pytest`, `ruff` (lint + format)

The owner develops on **Windows** in VS Code. Give PowerShell commands in docs, and use `pathlib` everywhere — never hard-code `/` or `\` separators.

## Meetily data reference

Verified against Meetily commit `2166bc6` (Nov 2026). **Meetily can change its schema in any release — always inspect the real database before relying on this.**

- **Database file (desktop app):** `meeting_minutes.sqlite` in the Tauri app data folder for `com.meetily.ai`
  - Windows: `%APPDATA%\com.meetily.ai\meeting_minutes.sqlite`
  - macOS: `~/Library/Application Support/com.meetily.ai/meeting_minutes.sqlite`
  - Older installs may have `meeting_minutes.db` instead. Make the path configurable; auto-detect only as a fallback.
- **Tables minutemaker may read:**
  - `meetings` — `id`, `title`, `created_at`, `updated_at`
  - `summary_processes` — `meeting_id`, `status`, `result` (JSON string with the AI summary), `updated_at`
  - `transcripts` — `meeting_id`, `transcript`, `timestamp`, `summary`, `action_items`, `key_points`
  - `meeting_notes` — `meeting_id`, `notes_markdown`, `notes_json` (notes the user typed during the meeting)
- **Prefer the summary** (`summary_processes.result`, only where `status` is completed) plus `meeting_notes`. Fall back to raw transcript text only if there's no summary.
- The DB uses WAL mode while Meetily is running. Read-only access is fine; never checkpoint, vacuum, or write.

## Guardrails (must follow)

### Data safety
1. **Never write to Meetily's database.** Open it read-only every time. No `INSERT`, `UPDATE`, `DELETE`, `ALTER`, `VACUUM`, or migrations against it.
2. **Never read the `settings`, `licensing`, or `transcript_settings` tables.** They contain the user's API keys and license data. Exclude them explicitly in code and in any schema-inspection helper.
3. **Never commit real meeting data.** Tests use a small synthetic fixture database built by a script in `tests/fixtures/`. Don't copy the owner's real database into the repo, and don't paste real meeting content into code, tests, docs, or commit messages.
4. **No secrets in the repo.** API keys and Google service-account JSON live in `.env` / a path referenced from `.env`, both gitignored. Keep `.env.example` up to date with every variable (placeholder values only). Before every commit, check `git diff --cached` for keys, tokens, emails, and file paths containing a username.

### Accuracy (leadership will see this)
5. **Never invent dates, owners, or goals.** If the notes don't state a due date, the field is `null` — not a guessed date. Relative deadlines ("by our next meeting") are resolved only by the rules in "Relative deadlines" above, with the original wording kept in `due_text`. The extraction prompt must say this explicitly, and tests must cover it.
6. **Every extracted item keeps its source**: meeting id, meeting date, and a short supporting quote from the notes, so the owner can check it.
7. **Validate all LLM output** with pydantic. On invalid output, retry once, then fail loudly with a clear message. Never publish partially parsed data.
8. **Publishing is dry-run by default.** `minutemaker publish` shows a diff (added / changed / removed rows) and only writes to Google Sheets with `--apply`. Never auto-publish from a scheduled job unless the owner explicitly configures it.
9. **Merging is idempotent.** Re-running on the same meeting must not create duplicate goals. Match goals on a stable key (project + normalized goal text), update changed fields, and record history (old due date → new due date) instead of overwriting silently.

### Privacy
- **The stakeholder dashboard contains company goals and dates. Never publish it anywhere public** — not GitHub Pages on this public repo, not a public gist or site. Generated dashboards go in a gitignored `output/` folder. Only document hosting options that keep it inside the company (internal web server, SharePoint/Google Drive file shared with specific people, or GitHub Pages from a separate *private* repo on a plan that supports it), and ask the owner before setting any of them up.
10. Sending notes to the Claude API sends them to Anthropic. The README must say so plainly, and the Ollama option must be documented for users whose company doesn't allow it.
11. Send the LLM only what it needs (summary + typed notes for one meeting) — never the whole database.

### Code and repo hygiene
12. **Don't vendor or copy Meetily's code.** Meetily is a separate install, listed as a prerequisite in the README. If you ever adapt code from it, keep its MIT copyright notice.
13. This repo is MIT-licensed. Don't add dependencies with incompatible licenses (e.g. AGPL) without asking.
14. **Git:** work on feature branches, small focused commits, no force-pushes to `main`, no rewriting published history. Ask before deleting files or branches.
15. **Ask the owner before:** changing the tech stack, adding a new external service, changing the Google Sheet's column layout once it's published, or anything that costs money.
16. Keep the README accurate. When behavior changes, update the README in the same commit.

## Task steps (build in this order)

Work one phase at a time. Each phase ends with passing tests and a commit. Check items off here as they're done.

### Reasoning effort per phase (must follow)

Each phase below is tagged with the reasoning effort it needs. Phases 0, 1, 4, 5 and 6 run at **high**. Phases 2 and 3 need **xhigh**: they cover the extraction prompt and the merge logic, where subtle bugs would put wrong dates or duplicates in front of leadership.

**Before starting any phase tagged xhigh**, stop and ask the owner to switch effort first, for example:

> Phase 2 needs xhigh reasoning. Please type `/effort`, choose **xhigh**, and then tell me to continue.

Do not start writing code for that phase until the owner confirms. When an xhigh phase is finished, remind the owner they can switch back to **high** with `/effort` for the next phase.

### Phase 0 — Scaffold  `effort: high`
- [ ] `pyproject.toml` (name `minutemaker`, Python ≥3.11, deps above, `minutemaker` console script)
- [ ] Package layout: `src/minutemaker/` with `cli.py`, `config.py`, `meetily.py`, `extract.py`, `models.py`, `store.py`, `publish/sheets.py`
- [ ] `LICENSE` (MIT, owner's name), `.gitignore` (Python, `.env`, `*.sqlite`, `*.db`, `goals.json`, `credentials/`, `output/`), `.env.example`, `config.example.toml`
- [ ] `ruff` + `pytest` configured; `minutemaker --help` runs

### Phase 1 — Read Meetily (read-only)  `effort: high`
- [ ] `config.py`: load `config.toml` + `.env`; resolve the Meetily DB path (config → OS default → clear error)
- [ ] `meetily.py`: read-only connection; `list_meetings(since=...)`; `get_meeting_content(meeting_id)` returning title, date, summary, typed notes
- [ ] `minutemaker meetings list` and `minutemaker meetings show <id>` commands
- [ ] Fixture DB builder in `tests/fixtures/` mirroring the schema above with fake meetings; tests for reading, missing summary, and missing DB

### Phase 2 — Extract goals with Claude  `effort: xhigh — ask the owner to switch before starting`
- [ ] `models.py`: pydantic `Project` → `Goal` → `Subgoal`. Goals and subgoals each have: title, owner, due_date (date | None), due_text (original wording, e.g. "by our next meeting"), status (enum not_started/in_progress/blocked/done), notes, source_meeting_id, source_meeting_date, source_quote
- [ ] `extract.py`: prompt that returns JSON only, groups everything by project → goal → subgoal, forbids guessing dates/owners, captures relative deadlines as `due_text`, and handles updates ("move the date to X", "that's done", "add a step to test it")
- [ ] `dates.py`: resolve `due_text` to `due_date` using the meeting date and the `meeting_days` schedule from config (see "Relative deadlines"); unit tests for "by our next meeting", "by Friday", "end of next week", and vague phrases staying `null`
- [ ] Model and provider come from config (`anthropic` default, `ollama` optional)
- [ ] `minutemaker extract <meeting_id>` prints a plain-English **meeting recap** for review, grouped by project, e.g.:
  ```
  Customer portal
    • Fix the login bug found in testing — due Thu Dec 17 (by our next meeting) — In progress
        ◦ Reproduce the bug — done
        ◦ Write the fix — due Thu Dec 17
        ◦ Test on staging — no date set
  ```
- [ ] Tests mock the LLM client; include cases with no dates, relative dates, changed dates, subgoals added to an existing goal, and invalid JSON

### Phase 3 — Local goal store  `effort: xhigh — ask the owner to switch before starting`
- [ ] `store.py`: load/save `goals.json` as projects → goals → subgoals; idempotent merge with change history at every level (a subgoal added in a later meeting attaches to its existing goal, not a duplicate)
- [ ] `minutemaker sync` = process all meetings not yet processed (track processed meeting ids)
- [ ] Store each meeting's recap (which goals/subgoals were set or changed in that meeting) so the dashboard can show "what was decided in each meeting"
- [ ] Tests: re-running the same meeting creates no duplicates; date changes are recorded in history; subgoals merge under the right goal

### Phase 4 — Publish to Google Sheets  `effort: high`
- [ ] `publish/sheets.py`: service-account auth; one "Goals" tab (Project, Goal, Subgoal, Owner, Due date, Due (as said), Status, Last updated, Source meeting — goal rows have an empty Subgoal column, subgoal rows sit directly under their goal) and one "History" tab
- [ ] `minutemaker publish` shows a dry-run diff; `--apply` writes
- [ ] Highlight overdue items (due date past and status not done) with conditional formatting
- [ ] Tests mock `gspread`

### Phase 5 — Docs and release  `effort: high`
- [ ] README: what it does, privacy note, prerequisites (Meetily, Python, Anthropic API key or Ollama, Google service account), step-by-step setup for Windows and macOS, how to share the Sheet with leadership, optional Looker Studio dashboard, tested Meetily version
- [ ] Example screenshots use fake data only
- [ ] Tag `v0.1.0`

### Phase 6 — Stakeholder dashboard (GUI for leadership)  `effort: high`

Goal: a simple page that **non-technical** stakeholders and leaders can open in a browser and understand in seconds — what's happening on each project, what's due, and what's late. No training, no jargon, no logins, no Python. It reads `goals.json` and works offline as a single file.

**Design rules (simplicity comes first):**
- Plain English everywhere: "Due Thursday, Dec 17", "Late by 3 days", "2 of 3 steps done". Never show ids, JSON, field names, or technical terms.
- Two levels of navigation, no more: **landing page (all projects) → one project**. Everything else is click-to-expand on that page.
- Big, obvious click targets; a visible "← All projects" back link; works with mouse, touch, and keyboard.
- Status always shown with words and an icon as well as color (On track ✓, Due soon ⏰, Late ⚠, Done ✔, Blocked ⛔).
- If a feature makes the page harder to understand, leave it out.

**Screens:**
- [ ] **Landing page — the big picture** (the first thing anyone sees). Everything at a high level, on one screen, no scrolling needed for a typical 5–10 projects:
  - A summary strip across the top: number of projects, goals due this week, late goals, goals done this month.
  - **All projects** as tiles: project name, one-line status in plain words ("On track", "1 goal late"), a progress bar ("4 of 7 goals done"), and the project's next deadline ("Next: Fix login bug · Thu Dec 17").
  - **Upcoming deadlines** across all projects: a short list of the next ~10 goal deadlines in date order (late ones first, marked ⚠), each showing date, goal, and project name. Clicking one opens that project with the goal expanded.
  - Optional single search box.
- [ ] **Project page — the details** (click a project tile or a deadline): the project's goals as a simple list, each showing title, owner, due date in plain words with the original phrase where relevant ("Thu Dec 17 · by our next meeting"), status, and "2 of 3 steps done". Click a goal to expand its **subgoals** as a checklist (✔ done, ○ to do) with their owners and dates. Click "Where did this come from?" to see the meeting date and supporting quote.
- [ ] **Recent meetings** (link on home page): one entry per meeting, newest first, with a short recap of what was decided — new goals, new subgoals, moved dates (old → new), things marked done. Each item links to its project.
- [ ] Goals and subgoals with no date show "No date set" — never a guessed date.

**Build:**
- [ ] `minutemaker dashboard` renders `output/dashboard.html` from `goals.json` with a `jinja2` template in `src/minutemaker/dashboard/`; `--open` opens it in the default browser. Navigation between screens happens inside the single file (simple vanilla JS, no frameworks).
- [ ] Self-contained: all CSS and JS inline, no network requests, opens from a file share or email attachment
- [ ] Readable on a laptop and a phone; good color contrast; clean print layout (a project page prints as a one-pager)
- [ ] Optional `minutemaker sync --dashboard` regenerates the dashboard after syncing (never publishes anything externally on its own)
- [ ] Tests: renders with fixture data; empty state ("No projects yet — run minutemaker sync"); goal with subgoals; goal without subgoals; no-date items; late calculation; relative-date display; output contains no `<script src=` or external URLs
- [ ] Show the owner a screenshot (fake data) before finishing and ask whether it's simple enough for leadership
- [ ] README section: how to generate the dashboard, screenshots using fake data only, and safe ways to share it inside the company (see the Privacy guardrail)

## Commands (PowerShell)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"

ruff check . ; ruff format .
pytest

minutemaker meetings list
minutemaker extract <meeting_id>
minutemaker sync
minutemaker publish          # dry run
minutemaker publish --apply  # writes to Google Sheets
minutemaker dashboard --open # builds output/dashboard.html and opens it
```

## Definition of done (every change)

- `ruff check .` and `pytest` pass
- No secrets, real meeting content, or personal paths in the diff
- README and `.env.example` updated if behavior or config changed
- This file's task checklist updated
