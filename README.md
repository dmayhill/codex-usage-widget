# Codex Usage Widget

A small Windows widget that keeps Codex and Antigravity usage visible while you work.

The widget displays its current version, `v 1.2.1`, in small, muted text
immediately to the left of the `x` close button.

It shows a stacked, color-coded dual-provider layout with **Codex** (green accent, `#4ade80`) on top and **Antigravity** (blue accent, `#60a5fa`) below, displaying remaining usage for:

- `5h`
- `Weekly`
- account plan (when provided by the CLI)
- reset time/date
- last refresh time (with independent per-provider error handling)

For Antigravity, the widget checks the signed-in CLI's status line for the plan at most once every 24 hours, including across widget restarts. It stores the last known plan locally and can display it while a new check is pending. Quotas refresh separately.

The widget is always on top, remembers its position and display preferences, refreshes on a configurable universal interval (5 minutes by default), and hides when Codex, ChatGPT desktop, or Antigravity is not the focused app. It emphasizes the focused provider, with a one-click way to expand or hide the other provider.

## Screenshot

No screenshot is bundled yet. The widget is a compact dark panel with stacked Codex and Antigravity sections designed to sit unobtrusively on screen while you work.

## Requirements

- Windows 10 or Windows 11
- Codex already logged in on the machine
- Python 3 with Tkinter, or the bundled Codex Python runtime
- [`uv`](https://docs.astral.sh/uv/)
- [`codex-cli-usage`](https://github.com/wakamex/codex-cli-usage)
- **For Antigravity tracking (optional for Codex-only use):** Google's official [`agy` CLI](https://antigravity.google/docs/cli/reference.md)

The widget uses Tkinter, Pillow, and pystray for its window and Windows notification-area menu. `codex-cli-usage` and `agy` are used as the external usage data sources.

## Install

Open PowerShell in this folder and run:

```powershell
.\scripts\install-windows.ps1
```

That script installs the pinned `codex-cli-usage` version (`0.1.7`) via `uv`, checks that Codex usage JSON can be read, and then runs a non-destructive check for the official `agy` CLI:

- If `uv` is missing, it prints official installation guidance (`winget install --id=astral-sh.uv -e`) and exits without downloading or executing a remote script.
- If `agy` is found (on `PATH` or `%LOCALAPPDATA%\agy\bin\agy.exe`), it runs `agy -p /usage --output-format json` as a smoke check (reminding you to run `agy` to sign in if usage data is not ready).
- If `agy` is missing, it prints the official Antigravity CLI documentation link (`https://antigravity.google/docs/cli/reference.md`) and warns cleanly without downloading or executing a remote script or failing Codex setup.

You can also install and verify the usage dependency manually:

```powershell
winget install --id=astral-sh.uv -e
uv tool install --force codex-cli-usage==0.1.7
codex-cli-usage json
```

For Antigravity usage tracking, install the official `agy` CLI (default Windows path `%LOCALAPPDATA%\agy\bin\agy.exe`), sign in via `agy`, and verify:

```powershell
agy -p /usage --output-format json
```

The installer and build pins are kept in [`scripts/dependency-versions.ps1`](scripts/dependency-versions.ps1).

If `uv` or `agy` is missing, the installer prints the official installation guidance. Neither the installer nor the packaging script downloads or executes a remote installation script.

## Run

Quiet launcher, recommended for normal use:

```powershell
.\start-codex-usage-widget.vbs
```

Visible launcher, useful for debugging startup errors:

```powershell
.\scripts\start-codex-usage-widget-debug.cmd
```

Reset-and-recenter launcher, useful if the widget gets remembered off-screen after an RDP session or monitor change:

```powershell
.\scripts\reset-codex-usage-widget-debug.cmd
```

The `.vbs` launcher starts the PowerShell launcher hidden, which avoids a startup console flash. The `-debug.cmd` launchers intentionally leave a visible console available when troubleshooting. Quiet mode only uses `pythonw.exe`; it does not fall back to console-subsystem Python, so a missing GUI Python runtime fails quietly instead of flashing a command window.

The widget adds a notification-area icon with commands to show and focus it, re-center it on the screen and bring it forward, relaunch it, or quit. The application’s named mutex prevents a second copy from starting; the launcher does not terminate arbitrary Python processes, which could interrupt unrelated work or race another launch.

The widget uses a named single-instance mutex, so repeated starts do not create duplicate widgets. The launcher selects a
Python runtime and starts the widget from the repository root.

## Repository layout

The committed operational layout keeps the quiet VBS entry point at the repository root and places the PowerShell and CMD
helpers under `scripts/`:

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

Run the root-level `.vbs` launcher for normal use. Use the helpers under `scripts/` for installation, debugging, reset,
and packaging; there are no root-level PowerShell or CMD launchers.

## Behavior

The widget is configured to:

- show only while the focused app is `codex.exe`, `chatgpt.exe` (ChatGPT desktop or Microsoft Store `OpenAI.Codex`), or `antigravity.exe`; Store/container windows use constrained title fallbacks (`Codex`, `ChatGPT Codex`, `ChatGPT`, or `Antigravity` / `<workspace> - Antigravity`, excluding browser tabs)
- remember its last dragged position
- clamp restored positions to the current monitor work area
- preserve the last known good position separately from the most recent attempt
- fall back to a centered position when no valid saved location exists
- refresh both providers concurrently on the configured interval (5 minutes by default), isolating errors per provider
- emphasize the focused provider and let you expand the other provider until focus changes
- open a centered settings window with Display, Focus, Colors, and About pages
- save settings alongside the local widget position; changes apply when you choose **Save**, and **Cancel** discards them
- hide for 20 seconds when you right-click it, so you can click whatever is behind it

The most useful switches live near the top of `codex_usage_widget.py`:

```python
REFRESH_SECONDS = 5 * 60
SHOW_ONLY_WHEN_CODEX_FOCUSED = True
HIDE_ON_HOVER = False
RIGHT_CLICK_HIDE_SECONDS = 20
CODEX_WINDOW_TITLE_PATTERNS = (
    r"^codex(?:\s|$)",
    r"^chatgpt\s+codex(?:\s|$)",
)
CHATGPT_WINDOW_TITLE_PATTERNS = (
    r"^chatgpt$",
)
ANTIGRAVITY_WINDOW_TITLE_PATTERNS = (
    r"^antigravity$",
    r".+\s[-–—]\s+antigravity(?:\s+\[.*\])?$",
)
TARGET_PROCESS_NAMES = {
    "codex.exe",
    "chatgpt.exe",
    "antigravity.exe",
}
```

The saved window position is written to:

```text
source run:   <repository>\codex_usage_widget_state.json
packaged run: %LOCALAPPDATA%\CodexUsageWidget\codex_usage_widget_state.json
```

Source runs keep the state file beside `codex_usage_widget.py`. Packaged runs keep it in the per-user local
application-data directory. The same file stores display preferences for provider visibility, 5h/weekly rows, accent
colors, and focus-aware collapsing. If a packaged executable finds the old state file beside the executable, it migrates
that state to the local-application-data path. Older geometry-only state files keep working with the default settings.
State files are machine-local and intentionally ignored by Git.

When startup, state persistence, or usage refresh fails, the widget writes bounded diagnostics beside the active state
file:

```text
source run:   <repository>\codex_usage_widget.log
packaged run: %LOCALAPPDATA%\CodexUsageWidget\codex_usage_widget.log
```

The log rotates at 256 KB and keeps one backup. Entries contain a timestamp, phase, exception type, and relevant paths;
usage payloads and exception messages are not copied into the log. Runtime logs and their rotated backups are ignored by
Git.

## Packaging and standalone distribution

For source deployment on another Windows PC:

1. Copy or clone this repository.
2. Run `.\scripts\install-windows.ps1`.
3. Run `.\start-codex-usage-widget.vbs`.

For a more app-like deployment, build a standalone executable:

```powershell
.\scripts\build-exe.ps1
```

That uses the pinned PyInstaller version through `uvx` (or `uv tool run`) and writes:

```text
dist\CodexUsageWidget.exe
```

Even with the standalone widget executable, the target machine still needs Codex login state and a working `codex-cli-usage` install (plus the `agy` CLI for the Antigravity section) unless the widget is later changed to call usage endpoints directly.

For the v1.0.0 standalone distribution workflow, run the installer check and `.\scripts\build-exe.ps1` on the build machine,
then distribute `dist\CodexUsageWidget.exe` as the executable release artifact. The generated `build/`, `dist/`, and
PyInstaller spec files remain local build outputs and are ignored by Git.

## Validation

Focused automated tests cover usage normalization, state migration and validation, diagnostics, provider focus detection
and display behavior, settings persistence, and launcher/packaging assumptions. Run them from the repository root with:

```powershell
python -m pytest -q
python -m compileall -q codex_usage_widget.py tests
```

The Windows CI workflow runs on pushes and pull requests. It uses Python 3.12, `pytest==8.4.1`, compiles the Python
sources, installs `uv==0.11.17` for the packaging smoke test, builds with the pinned PyInstaller version, and verifies
that `dist\CodexUsageWidget.exe` exists and is non-empty. The workflow does not publish a release.

For v1.0.0 release acceptance, the supported Microsoft Store Codex human visual walkthrough passed with no issues noted.
The separate non-Store Codex installation and validation is intentionally skipped because it is not required for the
supported environment and is not a release gate. Before distributing the standalone executable, still run the installer
check, confirm `codex-cli-usage json` returns usage data on the target machine, and run `.\scripts\build-exe.ps1`.

## Credits

Codex usage data is provided by [`wakamex/codex-cli-usage`](https://github.com/wakamex/codex-cli-usage), published on PyPI as `codex-cli-usage`.

Antigravity usage data is provided by Google's official [`agy` CLI](https://antigravity.google/docs/cli/reference.md).

This widget is a Windows/Tkinter display layer on top of those tools. It does not vendor or copy `codex-cli-usage` or `agy` source code.

## Notes

`codex-cli-usage` reports utilization percentages; this widget flips those values to show Codex-style remaining percentages. `agy -p /usage --output-format json` reports grouped quota buckets with `remaining_fraction` (`0.0–1.0`) and `reset_time`; the widget selects the `Gemini Models` group, converts the `5h` and `weekly` bucket fractions to `0–100%` remaining values, and treats epoch placeholder timestamps (`1970-01-01T00:00:00Z`) as `--`.
