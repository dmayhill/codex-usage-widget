# 05 — Stacked, Color-Coded Dual-Provider Widget UI

**Status:** pending  
**Blocked by:** Ticket 03, Ticket 04.  
**Target files:** `codex_usage_widget.py`, `tests/test_codex_usage_widget.py`.

## Context

Currently `UsageWidget` renders a single-provider `420x190` dark rounded-rect panel (`#2c2a2d` with `#44474d` border) scaled down to `MAX_SIDEBAR_WIDTH = 292`.

We want **Codex** (top) and **Antigravity** (bottom) stacked vertically inside the same narrow sidebar-friendly panel, each clearly **color-coded** with its own accent color, displaying 5-hour and weekly remaining percentages and reset times.

## Exact Design Decisions (Do Not Improvise)

### 1. Dimensions & Theme Constants
- Keep `BASE_WIDTH = 420`, `MAX_SIDEBAR_WIDTH = 292`, `MIN_SCALE = 0.68`, `MAX_SCALE = 1.0`.
- Change `BASE_HEIGHT = 305` (up from `190`).
- Add color constants:
  - `CODEX_ACCENT = "#4ade80"` (soft emerald green — Codex left accent bar, header, and % numbers)
  - `ANTIGRAVITY_ACCENT = "#60a5fa"` (sky blue — Antigravity left accent bar, header, and % numbers)
  - `DIVIDER = "#3a3d42"` (1px horizontal separator between sections)
- Keep existing `BG = "#202124"`, `PANEL = "#2c2a2d"`, `BORDER = "#44474d"`, `TEXT = "#f2f2f2"`, `MUTED = "#a8a8ad"`, `ERROR = "#ffb4a8"`.

### 2. Exact Unscaled Layout Coordinates (all scaled via `self.s(...)`)
- **Top header (`y=16`):**
  - `self.root.title("Usage Limits")`
  - `self.title = self.make_label("Usage Limits", 22, 16, font=self.font(13, "bold"))`
  - `self.version_label` anchored `"ne"` at `(self.width - self.s(44), self.s(18))`
  - `self.close_button` at `(self.width - self.s(28), self.s(20))`, size `22x22`
- **Codex section (`y=48..138`):**
  - Vertical accent bar on `self.canvas`: `create_rectangle(self.s(18), self.s(52), self.s(22), self.s(132), fill=CODEX_ACCENT, outline="")`
  - Section title: `self.make_label("Codex", 32, 48, font=self.font(10, "bold"), fg=CODEX_ACCENT)`
  - Plan label: `self.codex_plan = self.make_label("", 115, 49, font=self.font(9), fg=MUTED)` (also alias `self.plan = self.codex_plan` if needed for tests)
  - 5h row (`y=74`):
    - `self.make_label("5h", 36, 74, font=self.font(11, "bold"))`
    - `self.session_percent = self.make_label("--", 242, 74, font=self.font(11, "bold"), fg=CODEX_ACCENT, anchor="e", width=4)`
    - `self.session_reset = self.make_label("--", 290, 74, font=self.font(10), fg=MUTED, anchor="w", width=8)`
  - Weekly row (`y=104`):
    - `self.make_label("Weekly", 36, 104, font=self.font(11, "bold"))`
    - `self.weekly_percent = self.make_label("--", 242, 104, font=self.font(11, "bold"), fg=CODEX_ACCENT, anchor="e", width=4)`
    - `self.weekly_reset = self.make_label("--", 290, 104, font=self.font(10), fg=MUTED, anchor="w", width=8)`
- **Section divider (`y=146`):**
  - `self.canvas.create_line(self.s(20), self.s(146), self.width - self.s(20), self.s(146), fill=DIVIDER, width=1)`
- **Antigravity section (`y=156..246`):**
  - Vertical accent bar on `self.canvas`: `create_rectangle(self.s(18), self.s(160), self.s(22), self.s(240), fill=ANTIGRAVITY_ACCENT, outline="")`
  - Section title: `self.make_label("Antigravity", 32, 156, font=self.font(10, "bold"), fg=ANTIGRAVITY_ACCENT)`
  - Plan label: `self.antigravity_plan = self.make_label("", 140, 157, font=self.font(9), fg=MUTED)`
  - 5h row (`y=182`):
    - `self.make_label("5h", 36, 182, font=self.font(11, "bold"))`
    - `self.antigravity_session_percent = self.make_label("--", 242, 182, font=self.font(11, "bold"), fg=ANTIGRAVITY_ACCENT, anchor="e", width=4)`
    - `self.antigravity_session_reset = self.make_label("--", 290, 182, font=self.font(10), fg=MUTED, anchor="w", width=8)`
  - Weekly row (`y=212`):
    - `self.make_label("Weekly", 36, 212, font=self.font(11, "bold"))`
    - `self.antigravity_weekly_percent = self.make_label("--", 242, 212, font=self.font(11, "bold"), fg=ANTIGRAVITY_ACCENT, anchor="e", width=4)`
    - `self.antigravity_weekly_reset = self.make_label("--", 290, 212, font=self.font(10), fg=MUTED, anchor="w", width=8)`
- **Footer (`y=256..295`):**
  - `self.status = self.make_label("Loading...", 22, 258, font=self.font(8), fg=MUTED)` with `wraplength=self.s(155), justify="left"`
  - `self.hint = self.make_label("Right-click\nto hide 20s", 210, 256, font=self.font(8), fg=MUTED)` with `justify="center", wraplength=self.s(62)`
  - `self.refresh_button` at `(self.width - self.s(58), self.s(272))`, size `60x22`

### 3. Update `apply_codex_usage()` and `apply_antigravity_usage()`
- Ensure `apply_antigravity_usage(self, usage)` updates `self.antigravity_plan`, `self.antigravity_session_percent`, `self.antigravity_weekly_percent`, `self.antigravity_session_reset`, and `self.antigravity_weekly_reset` using the exact same `"--"` / `f"{val}%"` formatting as Codex.
- Ensure every new `Label` is added to `self.drag_handles` (handled automatically when created via `self.make_label(...)`).

### 4. Geometry Re-Clamping for Taller Window
- Check `apply_start_geometry()` (lines ~898–915): when restoring a saved position from `codex_usage_widget_state.json`, override the saved `width`/`height` with the current `self.width`/`self.height` **before** calling `clamp_geometry_to_work_area()`, so a saved position near the bottom edge of the monitor shifts upward instead of clipping off-screen after the height increase from `190` to `305`.

### 5. Unit Tests (`tests/test_codex_usage_widget.py`)
- Add a test confirming that a saved geometry from the old `190` height positioned near the bottom of the monitor is clamped cleanly into the work area for the new `305` height.
- Add tests confirming `apply_all_usage()` populates both Codex and Antigravity labels accurately.

## Acceptance Criteria

- [ ] Widget renders stacked Codex (emerald `#4ade80`) and Antigravity (sky blue `#60a5fa`) sections with 5h + weekly % and reset labels.
- [ ] All labels participate in drag-to-move.
- [ ] Saved positions near screen edges re-clamp cleanly with the taller `BASE_HEIGHT = 305`.
- [ ] `python -m pytest -q` and `python -m compileall -q codex_usage_widget.py tests` pass.
