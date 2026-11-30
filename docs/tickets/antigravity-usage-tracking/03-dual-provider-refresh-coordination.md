# 03 — Dual-Provider Refresh Coordination & Fault Isolation

**Status:** pending  
**Blocked by:** Ticket 02.  
**Can run in parallel with:** Ticket 04.  
**Target files:** `codex_usage_widget.py`, `tests/test_codex_usage_widget.py`.

## Context

Currently `UsageWidget` tracks a single `self.last_usage` dict and `refresh_worker()` calls only `load_usage()`. If `load_usage()` fails, the entire widget enters an error state.

With two providers (Codex and Antigravity), both must refresh on the same 5-minute schedule and manual `refresh` button click, and a failure in one provider must **not** prevent the other provider's usage from updating.

## Exact Tasks

1. **Add `load_all_usage()` in `codex_usage_widget.py`:**
   - Use standard-library `concurrent.futures.ThreadPoolExecutor(max_workers=2)` to run `load_usage()` and `load_antigravity_usage()` concurrently so one slow/timing-out CLI does not double total refresh latency.
   - Catch exceptions per provider independently and return:
     ```python
     {
         "codex": {"usage": codex_usage, "error": codex_error},
         "antigravity": {"usage": ag_usage, "error": ag_error},
     }
     ```
   - For any provider that raised an exception, record a bounded diagnostic via `write_diagnostic("refresh_codex", exc, (state_path(),))` or `write_diagnostic("refresh_antigravity", exc, (state_path(),))`. Never log payloads or exception text.
2. **Update `UsageWidget` refresh state and callbacks:**
   - Initialize `self.last_codex_usage = None` and `self.last_antigravity_usage = None` (keep `self.last_usage` synced to `self.last_codex_usage` if needed for backward compatibility).
   - Update `refresh_worker()` to call `load_all_usage()` and dispatch `self.apply_all_usage(results)` on the UI thread via `self.schedule_ui_callback(...)`, followed by `self.finish_refresh`.
   - Implement `apply_all_usage(self, results)`:
     - Update `self.last_codex_usage` if `results["codex"]["usage"]` is present; call `self.apply_codex_usage(...)` (which updates the Codex labels).
     - Update `self.last_antigravity_usage` if `results["antigravity"]["usage"]` is present; call `self.apply_antigravity_usage(...)` (stub/no-op if Ticket 05 UI labels aren't created yet, or cleanly update if present).
     - Status message rules:
       - Both succeeded → `"Updated " + datetime.now().strftime("%I:%M %p").lstrip("0")` (`error=False`).
       - Codex succeeded, Antigravity failed → `"Updated H:MM AM/PM\nAntigravity unavailable"` (`error=True`), preserving `self.last_antigravity_usage` if present.
       - Antigravity succeeded, Codex failed → `"Updated H:MM AM/PM\nCodex unavailable"` (`error=True`), preserving `self.last_codex_usage` if present.
       - Both failed → if either provider has last-known data, `"Refresh failed\nlast data shown"` (`error=True`); otherwise call `apply_refresh_error(codex_error or ag_error)`.
3. **Add unit tests in `tests/test_codex_usage_widget.py`:**
   - `load_all_usage()` returns both payloads when both succeed.
   - `load_all_usage()` isolates a Codex failure while returning Antigravity data (and logs `"refresh_codex"`).
   - `load_all_usage()` isolates an Antigravity failure while returning Codex data (and logs `"refresh_antigravity"`).
   - `apply_all_usage()` handles all four combinations (both ok, Codex-only ok, Antigravity-only ok, both failed with and without cached data).

## Acceptance Criteria

- [ ] `load_all_usage()` fetches Codex and Antigravity concurrently with independent error isolation.
- [ ] Diagnostics log phase/type/path only; no raw JSON or exception messages.
- [ ] Partial failure updates the healthy provider and preserves last-known data for the failed provider.
- [ ] `python -m pytest -q` and `python -m compileall -q codex_usage_widget.py tests` pass.
