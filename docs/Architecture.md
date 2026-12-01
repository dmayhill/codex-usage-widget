# Architecture

The runtime `APP_VERSION` matches the version in `pyproject.toml`. The header displays `v` followed by the version
in small, muted text immediately to the left of the `x` close button.

## High-level design

The application is a single Python/Tkinter process with four concerns:

1. Read usage data concurrently from `codex-cli-usage json` and `agy -p /usage --output-format json` (or their local fallback caches).
2. Normalize heterogeneous provider JSON into `5h` session and `Weekly` remaining percentages, plans, and reset labels.
3. Render and manage a stacked, color-coded Windows desktop widget (`BASE_WIDTH = 420`, `BASE_HEIGHT = 305`, default Codex and Antigravity accents), including focus-aware provider emphasis, per-provider visibility, scaling, persistence, and refresh scheduling.
4. Provide a separate Tk settings window with a widget preview, category navigation, provider cards, individual limit switches, focus behavior, and provider color selection.
5. Keep machine-local state and bounded diagnostics separate from source and packaged application files.

PowerShell, CMD, and VBScript files provide installation, launch, debug, reset, and packaging workflows around the Python entry point.

## Important files

- `codex_usage_widget.py`: application entry point and all widget, Windows API, dual-provider usage parsing, persistence, and refresh logic.
- `scripts/start-codex-usage-widget.ps1`: removes incompatible Tcl/Tk environment overrides, selects a Python runtime with Pillow and pystray, and starts the widget from the repository root; the application’s named mutex prevents duplicate instances.
- `start-codex-usage-widget.vbs`: starts the PowerShell launcher hidden for normal use.
- `scripts/start-codex-usage-widget-debug.cmd`: invokes the launcher with a visible troubleshooting console.
- `scripts/reset-codex-usage-widget.ps1` and `scripts/reset-codex-usage-widget-debug.cmd`: start with `--reset-position`.
- `scripts/install-windows.ps1`: installs `codex-cli-usage`, provisions the widget `.venv` with tray dependencies via `uv`, checks Codex JSON access, and non-destructively checks/smoke-tests Google's official `agy` CLI when available.
- `scripts/build-exe.ps1`: invokes PyInstaller through `uvx`.
- `scripts/dependency-versions.ps1`: shared exact pins for `codex-cli-usage` and PyInstaller.
- `tests/test_codex_usage_widget.py` and `tests/test_packaging_scripts.py`: focused automated coverage for runtime and workflow assumptions.
- `.github/workflows/windows-validation.yml`: Windows push/PR tests, compile check, and non-publishing packaging smoke test.
- `pyproject.toml`: package metadata and Python/Ruff configuration.

## Repository layout

The root-level `.vbs` file is the primary quiet launcher. Operational PowerShell and CMD helpers are kept under
`scripts/`; there are no root-level PowerShell or CMD launchers.

```text
.gitignore
LICENSE
README.md
codex_usage_widget.py
pyproject.toml
start-codex-usage-widget.vbs
.github/
docs/
scripts/
  build-exe.ps1
  dependency-versions.ps1
  install-windows.ps1
  reset-codex-usage-widget-debug.cmd
  reset-codex-usage-widget.ps1
  start-codex-usage-widget-debug.cmd
  start-codex-usage-widget.ps1
tests/
```

## Data flow

`UsageWidget.schedule_refresh()` triggers `refresh_async()`, whose background thread calls `load_all_usage()`. `load_all_usage()` runs `load_usage()` (Codex) and `load_antigravity_usage()` (Antigravity) concurrently in a `ThreadPoolExecutor(max_workers=2)` with per-provider error isolation. `focused_provider()` maps the foreground title/process to Codex (including ChatGPT desktop), Antigravity, or no tracked provider; `target_app_has_focus()` continues to provide the visibility predicate:

- **Codex (`load_usage()`):** `find_usage_command()` checks `PATH`, then configured/default Windows `uv` tool locations. `_load_usage_json()` invokes `codex-cli-usage json` (retrying once on subprocess, timeout, or JSON error, or falling back to `%USERPROFILE%\.codex\usage-limits.json`) and passes decoded data to `normalize_usage()`.
- **Antigravity (`load_antigravity_usage()`):** `find_antigravity_command()` checks `PATH` (`agy`) and Windows candidate paths (`%LOCALAPPDATA%\agy\bin\agy.exe`, `%USERPROFILE%\.local\bin\agy.exe`, `%LOCALAPPDATA%\Programs\antigravity\bin\agy.exe`). `_load_usage_json()` invokes `agy -p /usage --output-format json` with `ANTIGRAVITY_TIMEOUT_SECONDS = 20` (retrying once on subprocess, timeout, or JSON error, or falling back to `%USERPROFILE%\.gemini\antigravity\usage-limits.json`) and passes decoded data to `normalize_antigravity_usage()`.
- **Antigravity normalization (`normalize_antigravity_usage()`):** Supports Codex-style window keys as a fallback; otherwise extracts `groups` from `command.data.groups` (or unwrapped `data.groups` / `groups`), selects the `"Gemini Models"` group (case-insensitive `"gemini"` in group `name`, falling back to the first dict group), extracts the `5h` and `weekly` buckets, converts `0.0–1.0` `remaining_fraction` values via `parse_percent(..., fraction=True)`, and treats epoch placeholder timestamps (`"1970-01-01T00:00:00Z"` or `<= 0`) as `"--"`.

Normalized results are applied on the Tkinter thread by `apply_all_usage()` (`apply_codex_usage()` and `apply_antigravity_usage()`). If one provider fails, the working provider updates and the status line notes the unavailable provider; if both fail, last-known data is preserved when available.

## Dual-section UI layout and focus detection

The panel stacks two color-coded sections separated by a horizontal divider (`DIVIDER = "#3a3d42"`). The active provider is fully shown while the other collapses to a compact header when auto-focus view is enabled; a show control expands it until the next focus change. Provider and individual 5h/weekly rows can also be hidden in settings. Layout height and provider positions reflow to the visible content:

- **Codex section (`CODEX_ACCENT = "#4ade80"`):** left accent bar, `Codex` header + plan label, `5h` row, and `Weekly` row.
- **Antigravity section (`ANTIGRAVITY_ACCENT = "#60a5fa"`):** left accent bar, `Antigravity` header + plan label, `5h` row, and `Weekly` row.
- **Footer:** refresh status, right-click hide hint, and `refresh` button.

On startup, geometry and optional settings are loaded from `codex_usage_widget_state.json`. Source runs use the file beside the script. Frozen/packaged runs use `%LOCALAPPDATA%\CodexUsageWidget\codex_usage_widget_state.json` and migrate an adjacent executable-era state file when needed. Settings include auto-focus view, provider enabled state, 5h/weekly row visibility, and `#RRGGBB` accents. Missing or malformed values fall back field-by-field to defaults, so existing geometry-only state remains valid. Geometry is clamped to a monitor work area, restored or centered, and saved atomically with a `last_good` position. Visibility is checked every 250 ms by `target_app_has_focus()` (aliased as `codex_has_focus()`): it first matches `active_window_title()` against `TARGET_WINDOW_TITLE_PATTERNS` (`CODEX_WINDOW_TITLE_PATTERNS`, `CHATGPT_WINDOW_TITLE_PATTERNS`, `ANTIGRAVITY_WINDOW_TITLE_PATTERNS`) as the constrained Store/container fallback (excluding browser tabs), then falls back to `active_process_path()` basename matching against `TARGET_PROCESS_NAMES` (`codex.exe`, `chatgpt.exe`, `antigravity.exe`). Right-click temporarily withdraws the widget for 20 seconds.

The centered settings window uses a left category rail for Display, Focus, Colors, and About. Display shows a compact preview and side-by-side provider cards with master provider switches and per-window switches; accent colors are managed on Colors. Changes are staged until Save; Cancel discards the draft and Reset Page Defaults resets only the active page before applying it. A universal refresh interval is configurable from 1 to 10,000 minutes.

State and diagnostics use the same active application directory: source runs write `codex_usage_widget.log` beside the
script, while packaged runs write `%LOCALAPPDATA%\CodexUsageWidget\codex_usage_widget.log`. Diagnostics contain only
timestamp, phase, exception type, and relevant paths; the rotating log is capped at 256 KB with one backup and does not
copy exception messages or usage payloads.

## Key design decisions and constraints

- The Windows tray menu uses `pystray` and Pillow; `codex-cli-usage` and `agy` are external data sources rather than vendored code.
- Tkinter updates remain on the GUI thread; dual-provider usage retrieval runs in a daemon worker thread with concurrent per-provider futures.
- Windows APIs are accessed through `ctypes`; non-Windows execution has limited fallback behavior and is not the primary target.
- Geometry is persisted separately from source and ignored by Git because it is machine/user-specific.
- Packaged state belongs under per-user `%LOCALAPPDATA%`; source state remains adjacent to the script for simple local development. A legacy packaged state beside the executable is read only for migration.
- Launchers prefer `pythonw.exe` for normal use and preserve a visible debug path for diagnosing startup failures.
- The current launcher clears `TCL_LIBRARY` and `TK_LIBRARY` before selecting Python to avoid incompatible paths inherited from PyInstaller parents.
- Focus matching uses `TARGET_PROCESS_NAMES` (`codex.exe`, `chatgpt.exe`, `antigravity.exe`) plus constrained `TARGET_WINDOW_TITLE_PATTERNS` so Store/desktop Codex, ChatGPT desktop, and Antigravity keep the widget visible while browser tabs remain excluded.
- Installer and packaging scripts stop with official `uv` installation guidance when `uv` is unavailable, and `scripts/install-windows.ps1` warns with official `agy` CLI documentation when `agy` is missing without failing Codex setup; neither script executes remote bootstrap commands. Exact external-tool pins are loaded from `scripts/dependency-versions.ps1`.
- CI validates tests, compilation, and that packaging produces a non-empty executable; it does not publish artifacts or replace the recorded human visual acceptance evidence.

## v1.0.0 release acceptance and distribution

- The supported Microsoft Store Codex human visual walkthrough passed with no issues noted.
- The separate non-Store Codex installation and validation is intentionally skipped. It is not required for the supported
  environment and is not a release gate.
- The standalone executable workflow runs `scripts/install-windows.ps1` for the pinned usage dependency, then
  `scripts/build-exe.ps1` to produce `dist\CodexUsageWidget.exe`. That executable is the distribution artifact; the target
  machine still requires Codex login state and `codex-cli-usage`.

## Recommended reading order

Read `README.md`, then the constants and `load_usage()` / `load_antigravity_usage()` / `load_all_usage()` / `normalize_*` path in `codex_usage_widget.py`, followed by `target_app_has_focus()` and `UsageWidget` startup/geometry/visibility methods. Read `scripts/start-codex-usage-widget.ps1` next to understand runtime selection and process cleanup, then the install/build scripts for distribution behavior.
