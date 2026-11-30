# Project State

_Snapshot: 2026-11-30 (`v1.1.1`, release branch `codex/release-1.1.1`). The 1.1.1 settings, focus, and Antigravity plan updates are prepared for release._

## Purpose

The Codex Usage Widget is a small Windows always-on-top widget that displays Codex and Antigravity remaining usage for the 5-hour and weekly windows, reset information, plans, and refresh time while Codex, ChatGPT desktop, or Antigravity is in focus. Local preferences control provider visibility, individual windows, accent colors, and focus-aware collapsing.

## Status and maturity

The `v1.1.1` release includes the dual-provider widget, focus-aware layout, centered settings pages, configurable universal refresh interval, and a cached daily Antigravity plan lookup.

## Completed (v1.1.0 dual-provider feature)

- Concurrent `load_all_usage()` loader combining `codex-cli-usage json` and `agy -p /usage --output-format json` (`ANTIGRAVITY_TIMEOUT_SECONDS = 20`, with fallback caches and per-provider error isolation).
- `find_antigravity_command()` Windows discovery (`PATH`, `%LOCALAPPDATA%\agy\bin\agy.exe`, `%USERPROFILE%\.local\bin\agy.exe`, `%LOCALAPPDATA%\Programs\antigravity\bin\agy.exe`) and `normalize_antigravity_usage()` (`command.data.groups[].buckets[]`, Gemini group selection, `0.0–1.0` `remaining_fraction` conversion, epoch `1970-01-01T00:00:00Z` -> `"--"`, and Codex-style window key fallback).
- Stacked color-coded Tkinter panel (`BASE_WIDTH = 420`, `BASE_HEIGHT = 305`, `CODEX_ACCENT = "#4ade80"`, `ANTIGRAVITY_ACCENT = "#60a5fa"`) with independent Codex and Antigravity sections and partial-availability status reporting.
- Expanded `target_app_has_focus()` supporting `codex.exe`, `chatgpt.exe`, and `antigravity.exe` with constrained Store/container title patterns (`CODEX_WINDOW_TITLE_PATTERNS`, `CHATGPT_WINDOW_TITLE_PATTERNS`, `ANTIGRAVITY_WINDOW_TITLE_PATTERNS`) that exclude browser tabs.
- `v1.1.0` runtime/metadata bump (`pyproject.toml`, `APP_VERSION`) and non-destructive `agy` check/smoke-test in `scripts/install-windows.ps1` (without npm `antigravity-usage` or remote bootstrap scripts).
- Synchronized `README.md`, `docs/Architecture.md`, `docs/ProjectState.md`, `docs/tickets/antigravity-usage-tracking/contract.md`, and packaging/runtime automated tests.

## Completed follow-up UI improvements

- Focus detection now identifies Codex/ChatGPT or Antigravity. The focused provider stays expanded; the other collapses to a color-coded header with a one-click show control. Manual expansion lasts until focus changes.
- The Option 7 settings layout adds a category rail, current usage preview, and side-by-side provider cards. Each card has a whole-provider switch, independent 5h and weekly switches, and an accent color picker; Focus and Colors have their own category pages.
- Settings are staged in the dialog: Done applies them, Cancel discards them, and Reset defaults restores defaults in the draft. Preferences are validated and stored beside existing geometry, preserving geometry-only state files and `last_good` positions.
- Panel content and height reflow when providers or limit rows are hidden. When no provider is selected, the widget shows an empty-state message while keeping Settings available.

## Completed (v1.0.0 baseline)

- Tkinter widget with always-on-top, borderless dark-panel presentation.
- 5-hour and weekly usage display, reset formatting, plan display, and refresh status.
- Automatic refresh every five minutes, with one retry after transient usage-tool failures.
- Visibility tied to Codex focus, including a window-title fallback for Store-style Codex windows in the current worktree.
- Dragged-position persistence, monitor work-area clamping, last-known-good geometry, scaling for narrow sidebars, and reset/recenter support.
- Quiet `.vbs` launcher, visible debug launchers, Python-runtime candidate fallback, named single-instance mutex, and standalone PyInstaller build script.
- v1.0.0 runtime metadata and the subdued `v 1.0.0` label immediately left of the close button.
- Cleaned repository layout with the root `.vbs` entry point and operational PowerShell/CMD helpers under `scripts/`.
- Focused tests for usage parsing, state persistence/migration, bounded diagnostics, focus detection, refresh behavior, and launcher/packaging assumptions.
- Windows push/PR validation workflow covering tests, Python compilation, and a non-publishing standalone-package smoke check.
- Documentation synchronized with the v1.0.0 launcher, packaging, and release-acceptance state.

## Release boundary

- The supported Microsoft Store Codex human visual walkthrough passed with no issues noted. The separate non-Store Codex
  installation and validation is intentionally skipped because it is not required for the supported environment and is not
  a release gate.
- Tickets 05 and 06 integrated validation and supported visual sign-off passed. GitHub review/merge and publication are
  tracked by PR #4 and issue #3; the separate non-Store Codex installation remains intentionally outside the release gate.

## Remaining work and known limitations

- The widget depends on Codex login state + `codex-cli-usage`, and optionally Google's official `agy` CLI for Antigravity tracking; it does not call provider usage endpoints directly.
- Usage JSON normalization is heuristic for Codex and extracts the `Gemini Models` `5h`/`weekly` buckets from `agy -p /usage --output-format json` for Antigravity.
- Tkinter, Windows APIs, monitor behavior, and launcher/runtime selection are platform-specific.
- The standalone executable workflow is documented: run `scripts/install-windows.ps1`, then `scripts/build-exe.ps1`, and
  distribute the resulting `dist\CodexUsageWidget.exe`. The target machine still needs Codex login state/`codex-cli-usage` and (for Antigravity) `agy`.
- Generated build, distribution, specification, runtime-state, cache, and temporary validation artifacts remain ignored
  and are removed from the working tree after release publication when no longer needed.

## Validation and release

The repository contains configuration for Python `>=3.10`, Ruff line length, and PyInstaller packaging through the pinned
`uvx`/`uv tool run` path. `python -m pytest -q` runs the focused automated suite, and
`python -m compileall -q codex_usage_widget.py tests` checks Python compilation. The Windows workflow in
`.github/workflows/windows-validation.yml` runs those checks on pushes and pull requests, then builds and verifies a
non-empty `dist/CodexUsageWidget.exe` using Python 3.12, `pytest==8.4.1`, `uv==0.11.17`, and the shared PyInstaller pin.
The workflow does not publish the executable. The target machine still needs Codex authentication and a working
usage-data source.

## Operational Validation

- Supported Microsoft Store Codex human visual walkthrough: passed with no issues noted.
- Separate non-Store Codex installation and validation: intentionally skipped; it is not required for the supported
  environment and is not a release gate.
- Documentation/reference checks for ticket 04: performed locally; no application behavior or archived review evidence was
  changed.
- Integrated regression: 40 tests passed. Source compilation passed without writing bytecode. Pinned PyInstaller 6.21.0
  produced a non-empty standalone executable. GitHub workflow and release-publication state are tracked by PR #4 and
  issue #3.
- Settings/focus follow-up: 82 tests and 21 subtests passed; compilation and `git diff --check` passed. Native Windows
  visual inspection of the new dialog remains unverified because the launched Tk window did not appear in the desktop
  window inventory during this session.

## Priorities

1. Complete the v1.0.0 GitHub review, merge, tag, and publication workflow tracked by PR #4 and issue #3.
2. Keep the README, continuity docs, and CI workflow synchronized when runtime or packaging behavior changes.

## Future improvements

No additional UI backlog items are recorded in this snapshot.
