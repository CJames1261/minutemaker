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
minutemaker publish   → Google Sheet  → (optional) Looker Studio dashboard for leadership
```

The repo is **public and meant for other people to download and use**, so everything must be configurable, documented, and free of the owner's personal data.

## Tech stack (decided — don't swap without asking)

- **Python 3.11+**, packaged with `pyproject.toml` (installable with `pip install -e .`)
- **CLI:** `typer` — entry point `minutemaker`
- **Meetily access:** Python's built-in `sqlite3`, opened **read-only** (`file:...?mode=ro` URI)
- **LLM:** `anthropic` SDK. Default model `claude-haiku-5-5`; configurable (e.g. `claude-sonnet-5-5`). Optional local backend via Ollama for users who can't send notes to a cloud API.
- **Validation:** `pydantic` models for every LLM output
- **Google Sheets:** `gspread` + `google-auth` with a service account
- **Config:** `config.toml` for settings, `.env` for secrets (`python-dotenv`)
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
5. **Never invent dates, owners, or goals.** If the notes don't state a due date, the field is `null` — not a guessed date. The extraction prompt must say this explicitly, and tests must cover it.
6. **Every extracted item keeps its source**: meeting id, meeting date, and a short supporting quote from the notes, so the owner can check it.
7. **Validate all LLM output** with pydantic. On invalid output, retry once, then fail loudly with a clear message. Never publish partially parsed data.
8. **Publishing is dry-run by default.** `minutemaker publish` shows a diff (added / changed / removed rows) and only writes to Google Sheets with `--apply`. Never auto-publish from a scheduled job unless the owner explicitly configures it.
9. **Merging is idempotent.** Re-running on the same meeting must not create duplicate goals. Match goals on a stable key (project + normalized goal text), update changed fields, and record history (old due date → new due date) instead of overwriting silently.

### Privacy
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

Each phase below is tagged with the reasoning effort it needs. Phases 0, 1, 4 and 5 run at **high**. Phases 2 and 3 need **xhigh**: they cover the extraction prompt and the merge logic, where subtle bugs would put wrong dates or duplicates in front of leadership.

**Before starting any phase tagged xhigh**, stop and ask the owner to switch effort first, for example:

> Phase 2 needs xhigh reasoning. Please type `/effort`, choose **xhigh**, and then tell me to continue.

Do not start writing code for that phase until the owner confirms. When an xhigh phase is finished, remind the owner they can switch back to **high** with `/effort` for the next phase.

### Phase 0 — Scaffold  `effort: high`
- [ ] `pyproject.toml` (name `minutemaker`, Python ≥3.11, deps above, `minutemaker` console script)
- [ ] Package layout: `src/minutemaker/` with `cli.py`, `config.py`, `meetily.py`, `extract.py`, `models.py`, `store.py`, `publish/sheets.py`
- [ ] `LICENSE` (MIT, owner's name), `.gitignore` (Python, `.env`, `*.sqlite`, `*.db`, `goals.json`, `credentials/`), `.env.example`, `config.example.toml`
- [ ] `ruff` + `pytest` configured; `minutemaker --help` runs

### Phase 1 — Read Meetily (read-only)  `effort: high`
- [ ] `config.py`: load `config.toml` + `.env`; resolve the Meetily DB path (config → OS default → clear error)
- [ ] `meetily.py`: read-only connection; `list_meetings(since=...)`; `get_meeting_content(meeting_id)` returning title, date, summary, typed notes
- [ ] `minutemaker meetings list` and `minutemaker meetings show <id>` commands
- [ ] Fixture DB builder in `tests/fixtures/` mirroring the schema above with fake meetings; tests for reading, missing summary, and missing DB

### Phase 2 — Extract goals with Claude  `effort: xhigh — ask the owner to switch before starting`
- [ ] `models.py`: pydantic `Goal` (project, goal, owner, due_date: date | None, status: enum not_started/in_progress/blocked/done, notes, source_meeting_id, source_meeting_date, source_quote)
- [ ] `extract.py`: prompt that returns JSON only, forbids guessing dates/owners, and handles "move the date to X" updates
- [ ] Model and provider come from config (`anthropic` default, `ollama` optional)
- [ ] `minutemaker extract <meeting_id>` prints the extracted goals for review
- [ ] Tests mock the LLM client; include cases with no dates, changed dates, and invalid JSON

### Phase 3 — Local goal store  `effort: xhigh — ask the owner to switch before starting`
- [ ] `store.py`: load/save `goals.json`; idempotent merge with change history
- [ ] `minutemaker sync` = process all meetings not yet processed (track processed meeting ids)
- [ ] Tests: re-running the same meeting creates no duplicates; date changes are recorded in history

### Phase 4 — Publish to Google Sheets  `effort: high`
- [ ] `publish/sheets.py`: service-account auth; one "Goals" tab (Project, Goal, Owner, Due date, Status, Last updated, Source meeting) and one "History" tab
- [ ] `minutemaker publish` shows a dry-run diff; `--apply` writes
- [ ] Highlight overdue items (due date past and status not done) with conditional formatting
- [ ] Tests mock `gspread`

### Phase 5 — Docs and release  `effort: high`
- [ ] README: what it does, privacy note, prerequisites (Meetily, Python, Anthropic API key or Ollama, Google service account), step-by-step setup for Windows and macOS, how to share the Sheet with leadership, optional Looker Studio dashboard, tested Meetily version
- [ ] Example screenshots use fake data only
- [ ] Tag `v0.1.0`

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
```

## Definition of done (every change)

- `ruff check .` and `pytest` pass
- No secrets, real meeting content, or personal paths in the diff
- README and `.env.example` updated if behavior or config changed
- This file's task checklist updated
