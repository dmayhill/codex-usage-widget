# Antigravity Usage Tracking — Discovery Contract

**Produced by:** Ticket 01 (`01-antigravity-cli-and-process-discovery.md`), updated for official `agy` CLI  
**Consumed by:** Tickets 02, 04, and 06  
**Target CLI:** Google's official `agy` CLI (`%USERPROFILE%\AppData\Local\agy\bin\agy.exe`, verified version `1.5.20`)

---

## 1. Local Runtime Prerequisites (Observed on Workstation)

| Tool / Command | Status | Observed Path / Version |
|---|---|---|
| `agy` | **Installed** | `%USERPROFILE%\AppData\Local\agy\bin\agy.exe` (`1.5.20`) |
| `uv` | Installed | `%USERPROFILE%\.local\bin\uv.exe` (`uv 0.11.16`) |
| `codex-cli-usage` | Installed | `%USERPROFILE%\.local\bin\codex-cli-usage.exe` |
| `winget` | Installed | `%USERPROFILE%\AppData\Local\Microsoft\WindowsApps\winget.exe` |
| `python` | Installed | `%USERPROFILE%\AppData\Local\Programs\Python\Python313\python.exe` |
| `git` | Installed | `C:\Program Files\Git\cmd\git.exe` |

### Packaging & Install Notes (`agy`)

- Google's official `agy` CLI installs natively as a Windows binary under `%LOCALAPPDATA%\agy\bin\agy.exe` without requiring Node.js or npm.
- Official CLI documentation: `https://antigravity.google/docs/cli/reference.md`.
- `scripts/install-windows.ps1` performs a non-destructive check for `agy` (on `PATH` or `%LOCALAPPDATA%\agy\bin\agy.exe`) and runs `agy -p /usage --output-format json` as a smoke check when present, or prints official documentation guidance without executing any remote bootstrap script (`irm ... | iex`).

---

## 2. CLI Invocation & Windows Search Paths

### Invocation

- **Command name constant:** `ANTIGRAVITY_COMMAND_NAME = "agy"`
- **Arguments constant:** `ANTIGRAVITY_COMMAND_ARGS = ("-p", "/usage", "--output-format", "json")`
- **Timeout constant:** `ANTIGRAVITY_TIMEOUT_SECONDS = 20` (cold starts on `agy` took ~11s; `USAGE_TIMEOUT_SECONDS = 10` remains for `codex-cli-usage`)
- **Execution flags (Windows):** Use `usage_process_environment()`, `ANTIGRAVITY_TIMEOUT_SECONDS`, `USAGE_MAX_ATTEMPTS`, and hidden-window `STARTUPINFO` + `CREATE_NO_WINDOW`.

### Windows Discovery Order (`find_antigravity_command()`)

1. `shutil.which("agy")` (checks `PATH` via `PATHEXT`).
2. If not found and `sys.platform == "win32"`, check candidate files in order (deduplicated case-insensitively with `os.path.normcase`):
   - `%LOCALAPPDATA%\agy\bin\agy.exe` (official installer default)
   - `%USERPROFILE%\.local\bin\agy.exe`
   - `%LOCALAPPDATA%\Programs\antigravity\bin\agy.exe`
3. Optional local fallback cache path (when CLI is absent):
   - `ANTIGRAVITY_CACHE_PATH = Path.home() / ".gemini" / "antigravity" / "usage-limits.json"`

---

## 3. Verified Live JSON Output (`agy -p /usage --output-format json`)

```json
{
  "conversation_id": "",
  "status": "SUCCESS",
  "command": {
    "name": "usage",
    "data": {
      "groups": [
        {
          "name": "Gemini Models",
          "buckets": [
            {
              "id": "gemini-weekly",
              "name": "Weekly Limit Remaining",
              "window": "weekly",
              "remaining_fraction": 0.9092128276824951,
              "reset_time": "2026-12-05T03:49:55Z"
            },
            {
              "id": "gemini-5h",
              "name": "Five Hour Limit Remaining",
              "window": "5h",
              "remaining_fraction": 0.7136967182159424,
              "reset_time": "2026-11-30T05:28:25Z"
            }
          ]
        },
        {
          "name": "Claude and GPT models",
          "buckets": [
            {
              "id": "3p-weekly",
              "name": "Weekly Limit Remaining",
              "window": "weekly",
              "remaining_fraction": 1,
              "reset_time": "1970-01-01T00:00:00Z"
            },
            {
              "id": "3p-5h",
              "name": "Five Hour Limit Remaining",
              "window": "5h",
              "remaining_fraction": 1,
              "reset_time": "1970-01-01T00:00:00Z"
            }
          ]
        }
      ]
    }
  }
}
```

---

## 4. Percent Semantics & Field Mapping for `normalize_antigravity_usage()`

### Percent & Timestamp Semantics

1. **Remaining vs. Used:** `buckets[].remaining_fraction` is a **0.0–1.0 remaining fraction**.
   - Always pass `fraction=True` to `parse_percent(bucket.get("remaining_fraction"), fraction=True)` so `0.7136967...` -> `71`, `0.9092128...` -> `91`, `1` -> `100`, and `0` -> `0`.
2. **Reset Timestamp Format:** `buckets[].reset_time` is an ISO-8601 UTC timestamp string.
   - Epoch placeholder timestamps (`"1970-01-01T00:00:00Z"` or parsed/numeric timestamp `<= 0`) are treated as unavailable (`"--"`).
   - Valid `5h` timestamps format with `always_show_time=True`; valid `weekly` timestamps format with `always_show_time=False`.

### Field Mapping & Selection Rules

1. **Direct window fallback:** If `data` contains Codex-style window keys (`primary_window`/`five_hour`/`5h` or `secondary_window`/`weekly`/`7d`), parse those directly using `find_percent` / `format_reset`.
2. **Groups extraction:** Extract `groups` from `data["command"]["data"]["groups"]` (falling back to `data["data"]["groups"]` or `data["groups"]` if already unwrapped).
3. **Group selection:** Select the `"Gemini Models"` group (case-insensitive `"gemini"` in group `name`, falling back to the first dict group).
4. **Bucket extraction:**
   - `5h` bucket: `window == "5h"` or `"5h"` / `"five hour"` in `id`/`name`.
   - `weekly` bucket: `window == "weekly"` or `"weekly"` in `id`/`name`.
5. **`plan` extraction:** Extract via `_extract_plan(..., ("planType", "plan", "account_plan", "subscription"))`, returning `""` when absent.

---

## 5. Windows Process & Window Title Signatures (`target_app_has_focus()`)

### Verified Host Processes & Installed Packages

Inspected via `Get-CimInstance Win32_Process` and `Get-AppxPackage` on this workstation:

| App | Executable Basename (lowercase) | Observed Path | Notes |
|---|---|---|---|
| **Antigravity Desktop / IDE** | `antigravity.exe` | `%USERPROFILE%\AppData\Local\Programs\antigravity\Antigravity.exe` | Electron/VS Code-based app (`ProductVersion: 2.36.0.0`); also spawns `language_server.exe` (headless, no UI window) |
| **ChatGPT Desktop / Store Codex Host** | `chatgpt.exe` | `C:\Program Files\WindowsApps\OpenAI.Codex_26.1120.6357.0_x64__2p2nqsd0c76g0\app\ChatGPT.exe` | Same lowercase basename for standalone ChatGPT desktop and Store `OpenAI.Codex` |
| **Codex CLI / Helper** | `codex.exe` | `C:\Program Files\WindowsApps\OpenAI.Codex_26.1120.6357.0_x64__2p2nqsd0c76g0\app\resources\codex.exe` | Keep in `TARGET_PROCESS_NAMES` |

### Exact `TARGET_PROCESS_NAMES`

```python
TARGET_PROCESS_NAMES = {
    "codex.exe",
    "chatgpt.exe",
    "antigravity.exe",
}
```

- Removing the `CODEX_PACKAGE_MARKER` restriction on `chatgpt.exe` allows both Store `OpenAI.Codex` (`ChatGPT.exe`) and standalone ChatGPT desktop (`chatgpt.exe`) to keep the widget visible, while web browsers (`chrome.exe`, `msedge.exe`, `firefox.exe`, etc.) remain excluded.

### Exact `TARGET_WINDOW_TITLE_PATTERNS`

Matched against `title = (active_window_title() or "").strip().lower()` as the Store/container fallback when `OpenProcess` fails:

```python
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
TARGET_WINDOW_TITLE_PATTERNS = (
    CODEX_WINDOW_TITLE_PATTERNS
    + CHATGPT_WINDOW_TITLE_PATTERNS
    + ANTIGRAVITY_WINDOW_TITLE_PATTERNS
)
```

- **Why `^antigravity$` instead of `^antigravity(?:\s|$)`:** A broad prefix regex `^antigravity(?:\s|$)` would falsely match browser tabs such as `"Antigravity Docs - Edge"` or `"Antigravity - Google Chrome"`. Anchoring exact `^antigravity$` plus suffix `.+\s[-–—]\s+antigravity(?:\s+\[.*\])?$` matches VS Code/Electron workspace titles (`"<workspace> - Antigravity"`) and the bare app title (`"Antigravity"`) while rejecting browser tabs ending in `- Edge`, `- Google Chrome`, etc. Meanwhile, because `Antigravity.exe` is installed in `%LOCALAPPDATA%\Programs\antigravity\` (not `WindowsApps`), `active_process_path()` resolves `"antigravity.exe"` directly via `TARGET_PROCESS_NAMES` for any window title variant.
