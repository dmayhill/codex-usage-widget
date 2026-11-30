# 06 — Installer, Dependency Pins, Version Bump, and Documentation

**Status:** pending  
**Blocked by:** Tickets 01, 02, 04, 05.  
**Target files:** `scripts/dependency-versions.ps1`, `scripts/install-windows.ps1`, `pyproject.toml`, `codex_usage_widget.py`, `tests/test_packaging_scripts.py`, `README.md`, `docs/Architecture.md`, `docs/ProjectState.md`.

## Context

The repository keeps external dependency pins in `scripts/dependency-versions.ps1`, enforces that `APP_VERSION` in `codex_usage_widget.py` matches `pyproject.toml` (verified by `tests/test_packaging_scripts.py`), and prohibits executing remote bootstrap scripts in installers.

## Exact Tasks

1. **Bump version to `1.1.0`:**
   - Update `version = "1.1.0"` in `pyproject.toml`.
   - Update `APP_VERSION = "1.1.0"` in `codex_usage_widget.py`.
2. **Update dependency pins and installer (`scripts/dependency-versions.ps1`, `scripts/install-windows.ps1`):**
   - Based on `docs/tickets/antigravity-usage-tracking/contract.md`, add the pinned version/package reference for `antigravity-usage` in `scripts/dependency-versions.ps1` (e.g., `$AntigravityUsageVersion`).
   - In `scripts/install-windows.ps1`:
     - Keep the existing `uv` + `codex-cli-usage` install and check intact.
     - Add an Antigravity CLI check/install step: if `npm` is available, install/check `antigravity-usage` at the pinned version (without running any remote `curl | iex` bootstrap script); if `npm` is missing, print official Node.js install guidance and warn clearly without breaking Codex setup.
     - Run `antigravity-usage --json` smoke check if installed and report whether Antigravity usage data is ready.
3. **Update packaging tests (`tests/test_packaging_scripts.py`):**
   - Verify version parity (`1.1.0`), pinned dependency variables, and no remote-execution bootstrap commands in `scripts/install-windows.ps1`.
4. **Update documentation:**
   - `README.md`: document Antigravity + Codex dual tracking, color-coded stacked layout, Antigravity/ChatGPT/Codex focus detection, and `antigravity-usage` prerequisite.
   - `docs/Architecture.md`: update data flow (`load_all_usage()`, `find_antigravity_command()`, `normalize_antigravity_usage()`), focus detection (`target_app_has_focus()`), and dual-section UI layout.
   - `docs/ProjectState.md`: add an updated snapshot noting the `feat/antigravity-usage-tracking` feature state.

## Acceptance Criteria

- [ ] `pyproject.toml` and `codex_usage_widget.py` both report version `1.1.0`.
- [ ] `scripts/install-windows.ps1` and `scripts/dependency-versions.ps1` handle `antigravity-usage` cleanly with pinned versions and no remote bootstrap execution.
- [ ] `README.md`, `docs/Architecture.md`, and `docs/ProjectState.md` accurately reflect the new dual-provider behavior.
- [ ] `python -m pytest -q` (including `tests/test_packaging_scripts.py`) and `python -m compileall -q codex_usage_widget.py tests` pass.
