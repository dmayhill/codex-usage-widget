# 01 — Discovery Spike: `antigravity-usage` CLI & Windows Process Signatures

**Status:** pending  
**Blocked by:** None — start here first.  
**Produces:** `docs/tickets/antigravity-usage-tracking/contract.md` (consumed by Tickets 02, 04, and 06).  
**Code changes:** None. Do not edit Python, PowerShell, or test files in this ticket.

## Context

The widget currently shells out to `codex-cli-usage json` (located via `PATH` or `uv` tool paths) and detects Codex focus via foreground window title patterns and process executable names (`codex.exe`, `chatgpt.exe` under `\windowsapps\openai.codex_`).

We have decided to fetch Google Antigravity usage via an external CLI (`antigravity-usage --json` from `skainguyen1412/antigravity-usage`, or a verified equivalent if unavailable) and display Antigravity's overall/primary **5-hour** and **weekly** remaining usage alongside Codex. We also need the widget to stay visible when either **Antigravity** (desktop/IDE) or **ChatGPT desktop / Codex** is focused.

## Exact Tasks

1. **Check local runtime prerequisites on Windows:**
   - Check whether `node`, `npm`, `npx`, `uv`, and `antigravity-usage` are installed (`Get-Command`).
   - Record the exact versions and install paths.
2. **Verify `antigravity-usage` installation and `--json` output:**
   - Check how `antigravity-usage` is installed/invoked on Windows (npm global, `npx`, or local clone/build).
   - Run `antigravity-usage --json` (and test `--method local` / `--method google` if needed) to observe the real JSON payload.
   - If `antigravity-usage` is not yet installed, report the exact install command needed (or install it if authorized by the user) and capture the real JSON structure.
3. **Define the exact JSON → Widget mapping:**
   - Identify which JSON keys correspond to:
     - `plan` (account tier, e.g. Pro / Ultra / Free)
     - `session_percent` (5-hour rolling window remaining %, 0–100)
     - `session_reset` (5-hour reset timestamp/duration)
     - `weekly_percent` (weekly cap remaining %, 0–100)
     - `weekly_reset` (weekly reset timestamp/duration)
   - Explicitly note whether percentages in the JSON are **remaining** or **used**, and whether they are **0–1 fractions** or **0–100 integers/floats**.
   - If the JSON returns per-model quotas instead of a single overall quota, specify the deterministic selection rule for the "overall/primary" 5-hour and weekly numbers (e.g., primary/active Gemini model or lowest remaining % across primary models).
4. **Capture exact Windows process names and window titles:**
   - Inspect running processes (`Get-Process` / `MainWindowTitle` / `Path`) for:
     - Antigravity desktop app / IDE
     - ChatGPT desktop app (if installed/running)
     - Codex app (if running)
   - Record exact executable basenames (lowercase) and reliable window title regex patterns (handling Microsoft Store apps that may deny `OpenProcess`).
5. **Write `docs/tickets/antigravity-usage-tracking/contract.md`** containing:
   - Sanitized sample JSON from `antigravity-usage --json` (redact any emails, account IDs, or tokens).
   - Exact CLI invocation command, flags, and Windows search paths.
   - Exact field mapping table for `normalize_antigravity_usage()`.
   - Exact process names and window title regexes for `target_app_has_focus()`.

## Acceptance Criteria

- [ ] `docs/tickets/antigravity-usage-tracking/contract.md` is created and complete.
- [ ] Sample JSON is sanitized (no PII, emails, or credentials).
- [ ] Percent semantics (remaining vs. used, fraction vs. 0–100) and reset timestamp format are explicitly documented.
- [ ] Exact Windows executable names and title patterns for Antigravity and ChatGPT desktop are documented.
- [ ] No source code files were modified.
