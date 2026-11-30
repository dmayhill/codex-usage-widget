# 04 — Foreground Focus Detection for Antigravity, ChatGPT, and Codex

**Status:** pending  
**Blocked by:** Ticket 01 (`docs/tickets/antigravity-usage-tracking/contract.md`).  
**Can run in parallel with:** Tickets 02 and 03.  
**Target files:** `codex_usage_widget.py`, `tests/test_codex_usage_widget.py`.

## Context

Read `docs/tickets/antigravity-usage-tracking/contract.md` first.  
Currently, `codex_has_focus()` (lines ~194–212 of `codex_usage_widget.py`) only returns `True` when:
- Window title matches `CODEX_WINDOW_TITLE_PATTERNS` (`^codex(?:\s|$)`, `^chatgpt\s+codex(?:\s|$)`), OR
- Process name is `codex.exe`, OR
- Process name is `chatgpt.exe` **and** `CODEX_PACKAGE_MARKER` (`\windowsapps\openai.codex_`) is in the full path.

The user wants the widget to come to the foreground when focused on **Antigravity (desktop/IDE)** OR **ChatGPT desktop / Codex** (and NOT web browser tabs).

## Exact Tasks

1. **Update focus constants in `codex_usage_widget.py`:**
   - Keep `SHOW_ONLY_WHEN_CODEX_FOCUSED = True` (or alias `SHOW_ONLY_WHEN_TARGET_FOCUSED = SHOW_ONLY_WHEN_CODEX_FOCUSED` so any existing test monkeypatching `SHOW_ONLY_WHEN_CODEX_FOCUSED` keeps working).
   - Define:
     - `CHATGPT_WINDOW_TITLE_PATTERNS = (r"^chatgpt$",)` (exact match only, so browser titles like `"ChatGPT - Google Chrome"` do **not** match).
     - `ANTIGRAVITY_WINDOW_TITLE_PATTERNS` using the exact verified title patterns from `contract.md` (e.g., `r"^antigravity(?:\s|$)"` and any IDE suffix pattern like `r".+\s[-–—]\s+antigravity$"` if confirmed in `contract.md`).
     - `TARGET_WINDOW_TITLE_PATTERNS = CODEX_WINDOW_TITLE_PATTERNS + CHATGPT_WINDOW_TITLE_PATTERNS + ANTIGRAVITY_WINDOW_TITLE_PATTERNS`
     - `TARGET_PROCESS_NAMES` using the exact lowercase executable basenames from `contract.md` (at minimum `{"codex.exe", "chatgpt.exe", "antigravity.exe"}`).
2. **Implement `target_app_has_focus()` and preserve `codex_has_focus()`:**
   - In `target_app_has_focus()`:
     1. If `not SHOW_ONLY_WHEN_CODEX_FOCUSED`: return `True`.
     2. Read `title = (active_window_title() or "").strip().lower()`. If any pattern in `TARGET_WINDOW_TITLE_PATTERNS` matches `title`, return `True` (keeps Microsoft Store title-first fallback working when `OpenProcess` fails).
     3. Read `process_path = (active_process_path() or "").lower()` (catch `OSError` and return `False`).
     4. Extract `process_name = Path(process_path).name`.
     5. Return `True` if `process_name in TARGET_PROCESS_NAMES`, else `False`.
   - Keep `def codex_has_focus(): return target_app_has_focus()` so existing callers/tests importing `codex_has_focus` remain compatible.
   - Update `UsageWidget.update_visibility()` to call `target_app_has_focus()`.
3. **Add/update unit tests in `tests/test_codex_usage_widget.py`:**
   - Returns `True` for Antigravity process (`antigravity.exe` / verified name) and Antigravity title fallback when process path is inaccessible.
   - Returns `True` for standalone ChatGPT desktop (`chatgpt.exe` outside `\windowsapps\openai.codex_`) and `ChatGPT` title fallback.
   - Returns `True` for Codex (`codex.exe` and Store Codex title/path).
   - Returns `False` for unrelated apps (e.g., `chrome.exe` with title `"ChatGPT - Google Chrome"` or `"Antigravity Docs - Edge"`, `notepad.exe`, `code.exe`).

## Acceptance Criteria

- [ ] Widget shows for Antigravity desktop/IDE, ChatGPT desktop, and Codex.
- [ ] Widget stays hidden for web browsers and unrelated apps.
- [ ] Store-app title-first fallback still works when `active_process_path()` returns `""` or raises `OSError`.
- [ ] `python -m pytest -q` and `python -m compileall -q codex_usage_widget.py tests` pass.
