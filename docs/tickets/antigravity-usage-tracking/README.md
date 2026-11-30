# Antigravity Usage Tracking — Ticket Index

**Branch:** `feat/antigravity-usage-tracking`  
**Goal:** Display Google Antigravity 5-hour and weekly usage limits stacked below Codex in the same color-coded widget panel, and show the widget whenever Antigravity, ChatGPT desktop, or Codex is in focus.

## Dependency Graph & Execution Order

```text
01 (Discovery Spike: CLI schema & Windows process/titles)
 ├──► 02 (Antigravity CLI discovery, loader & normalizer)
 │     └──► 03 (Dual-provider refresh & fault isolation)
 │           └──► 05 (Stacked, color-coded UI & geometry clamping)
 └──► 04 (Foreground focus detection: Antigravity + ChatGPT + Codex)  [parallel with 02/03]
                   │
                   ▼
             06 (Installer, version bump, packaging & docs)  [after 01, 02, 04, 05]
                   │
                   ▼
             07 (Integrated regression, build smoke check & visual sign-off)
```

## Ticket Summary

| # | Ticket | Blocked By | Parallelizable With | Target Files |
|---|---|---|---|---|
| 01 | [01-antigravity-cli-and-process-discovery.md](./01-antigravity-cli-and-process-discovery.md) | None | — | `docs/tickets/antigravity-usage-tracking/contract.md` |
| 02 | [02-antigravity-usage-loader-and-normalizer.md](./02-antigravity-usage-loader-and-normalizer.md) | 01 | 04 | `codex_usage_widget.py`, `tests/test_codex_usage_widget.py` |
| 03 | [03-dual-provider-refresh-coordination.md](./03-dual-provider-refresh-coordination.md) | 02 | 04 | `codex_usage_widget.py`, `tests/test_codex_usage_widget.py` |
| 04 | [04-foreground-focus-detection.md](./04-foreground-focus-detection.md) | 01 | 02, 03 | `codex_usage_widget.py`, `tests/test_codex_usage_widget.py` |
| 05 | [05-stacked-color-coded-ui.md](./05-stacked-color-coded-ui.md) | 03, 04 | — | `codex_usage_widget.py`, `tests/test_codex_usage_widget.py` |
| 06 | [06-installer-packaging-and-docs.md](./06-installer-packaging-and-docs.md) | 01, 02, 04, 05 | — | `scripts/`, `pyproject.toml`, `codex_usage_widget.py`, `tests/test_packaging_scripts.py`, `README.md`, `docs/` |
| 07 | [07-integrated-validation-and-visual-signoff.md](./07-integrated-validation-and-visual-signoff.md) | 06 | — | Verification only (no code edits unless fixing regressions) |

## Shared Rules for All Implementing Sub-Agents

- Work only on branch `feat/antigravity-usage-tracking`; do not commit unless explicitly instructed.
- Keep `codex_usage_widget.py` standard-library Python only (`>=3.10`, no third-party Python imports).
- Preserve all existing Codex behavior and tests; do not break `load_usage()`, `normalize_usage()`, or existing state migration.
- Never log raw usage JSON payloads, account emails, tokens, or exception messages in `codex_usage_widget.log` (keep bounded diagnostic logging to phase, exception type, and paths).
- Put any temporary test/build files in a repo-local `temp\<purpose>\<run-id>\` directory and remove them when done.
