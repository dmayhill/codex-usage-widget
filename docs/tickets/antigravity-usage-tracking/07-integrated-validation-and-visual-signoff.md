# 07 — Integrated Regression, Build Smoke Check, and Manual Visual Sign-Off

**Status:** pending  
**Blocked by:** Ticket 06.  
**Target files:** Verification only (fix regressions only if discovered).

## Context

Before merging `feat/antigravity-usage-tracking` into `main`, run the same validation checks enforced by `.github/workflows/windows-validation.yml` plus a live Windows visual walkthrough confirming both providers and all focus targets work on Dan's machine.

## Exact Tasks

1. **Automated regression & compilation checks:**
   - Set `TEMP`, `TMP`, `TMPDIR`, and `--basetemp` to a unique repo-local directory `temp\pytest\validation-run\`.
   - Run `python -m pytest -q --basetemp="temp\pytest\validation-run"` (via the environment with `pytest` or `uvx --with pytest==8.4.1`).
   - Run `python -m compileall -q codex_usage_widget.py tests`.
   - Clean up `temp\pytest\validation-run\` after completion.
2. **Standalone executable smoke check:**
   - Run `scripts/build-exe.ps1` and verify `dist\CodexUsageWidget.exe` is produced and non-empty.
   - Clean up temporary build artifacts (`build/`, `dist/`, `*.spec`) afterward unless Dan wants to keep the `.exe` for testing.
3. **Manual Windows visual walkthrough checklist (with Dan):**
   - Launch widget via `scripts/start-codex-usage-widget-debug.cmd` (or `start-codex-usage-widget.vbs`).
   - [ ] Widget appears when **Antigravity** is focused.
   - [ ] Widget appears when **ChatGPT desktop** is focused.
   - [ ] Widget appears when **Codex** is focused.
   - [ ] Widget hides when focusing a browser tab, Explorer, or Notepad.
   - [ ] Codex section (emerald green) displays 5h & weekly % and reset times cleanly without clipping.
   - [ ] Antigravity section (sky blue) displays 5h & weekly % and reset times cleanly without clipping.
   - [ ] Dragging, right-click 20s hide, `refresh` button, and `scripts/reset-codex-usage-widget.ps1` all work cleanly.
   - [ ] `codex_usage_widget.log` contains no raw JSON payloads or PII.

## Acceptance Criteria

- [ ] All automated tests and `compileall` pass with zero failures.
- [ ] PyInstaller build produces a non-empty executable.
- [ ] Manual visual walkthrough checklist passes with no clipping or focus issues.
- [ ] Working tree has no stray `temp/` or build artifacts left behind.
