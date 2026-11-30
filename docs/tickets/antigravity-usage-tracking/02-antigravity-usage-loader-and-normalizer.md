# 02 — Antigravity Usage Command Discovery, Loader, and Normalizer

**Status:** pending  
**Blocked by:** Ticket 01 (`docs/tickets/antigravity-usage-tracking/contract.md`).  
**Can run in parallel with:** Ticket 04.  
**Target files:** `codex_usage_widget.py`, `tests/test_codex_usage_widget.py`.

## Context

Read `docs/tickets/antigravity-usage-tracking/contract.md` first.  
In `codex_usage_widget.py`, Codex usage is loaded via:
- `USAGE_COMMAND_NAME = "codex-cli-usage"`
- `find_usage_command()` (lines ~704–746)
- `normalize_usage(data)` (lines ~602–635)
- `load_usage()` (lines ~748–786)

Do **not** modify `UsageWidget` UI or `refresh_worker()` in this ticket; keep changes isolated to the Antigravity data-fetching and normalization functions plus their unit tests.

## Exact Tasks

1. **Add Antigravity constants in `codex_usage_widget.py`:**
   - `ANTIGRAVITY_COMMAND_NAME = "antigravity-usage"` (or the exact command name in `contract.md`).
   - `ANTIGRAVITY_CACHE_PATH = Path.home() / ".gemini" / "antigravity" / "usage-limits.json"` for optional local JSON fallback.
2. **Implement `find_antigravity_command()`:**
   - First check `shutil.which(ANTIGRAVITY_COMMAND_NAME)`.
   - On Windows (`sys.platform == "win32"`), also check standard Node/npm and user bin paths documented in `contract.md` (e.g., `%APPDATA%\npm\antigravity-usage.cmd`, `%LOCALAPPDATA%\npm\antigravity-usage.cmd`, `%USERPROFILE%\.local\bin\antigravity-usage.exe`).
   - Deduplicate candidate paths case-insensitively (`os.path.normcase`) and return the first existing file path as `str`, or `None`.
3. **Implement `normalize_antigravity_usage(data)`:**
   - Follow the exact JSON mapping and primary-model selection rule from `contract.md`.
   - Reuse existing helpers (`parse_percent`, `parse_remaining`, `find_percent`, `format_reset`) so percent semantics stay identical to Codex:
     - Remaining percentage as an integer `0..100` (or `None` if missing/malformed).
     - `1` means 1% (not 100%) unless explicitly flagged as a fraction (`fraction=True`).
     - `session_reset` formatted with `format_reset(..., always_show_time=True)` (default `"--"`).
     - `weekly_reset` formatted with `format_reset(...)` (default `"--"`).
   - Return the exact normalized dict shape:
     ```python
     {
         "plan": str,
         "session_percent": int | None,
         "session_reset": str,
         "weekly_percent": int | None,
         "weekly_reset": str,
     }
     ```
4. **Implement `load_antigravity_usage()`:**
   - Resolve command via `find_antigravity_command()`.
   - If found, run `[command, "--json"]` (plus any required flags from `contract.md`) using:
     - `usage_process_environment()`
     - `USAGE_TIMEOUT_SECONDS`
     - Windows hidden-window `STARTUPINFO` + `CREATE_NO_WINDOW`
     - `USAGE_MAX_ATTEMPTS` retries with `REFRESH_RETRY_SECONDS` delay on `subprocess.CalledProcessError`, `subprocess.TimeoutExpired`, or `json.JSONDecodeError`.
   - If command is not found, check `ANTIGRAVITY_CACHE_PATH` and parse it with `normalize_antigravity_usage()` if it exists.
   - Otherwise raise `RuntimeError("No Antigravity usage data yet. Install antigravity-usage, then run antigravity-usage --json.")`.
5. **Preserve backward compatibility:**
   - Do not change the signature or behavior of `find_usage_command()`, `normalize_usage()`, or `load_usage()`.
6. **Add unit tests in `tests/test_codex_usage_widget.py`:**
   - `find_antigravity_command()` finds PATH command and Windows fallback paths.
   - `normalize_antigravity_usage()` handles the real schema from `contract.md`, missing windows, malformed values, and remaining vs. used percent conversion.
   - `load_antigravity_usage()` retries once on transient subprocess/JSON failure, falls back to local cache when CLI is absent, and raises `RuntimeError` when neither exists.

## Acceptance Criteria

- [ ] `find_antigravity_command()`, `normalize_antigravity_usage()`, and `load_antigravity_usage()` are implemented in `codex_usage_widget.py`.
- [ ] All existing tests continue to pass unchanged.
- [ ] New unit tests cover discovery, normalization, retry, and fallback cache.
- [ ] `python -m pytest -q` and `python -m compileall -q codex_usage_widget.py tests` pass.
