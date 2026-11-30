import json
import os
import re
import socket
import tempfile
import threading
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import Mock, patch

import codex_usage_widget as widget


class VersionContractTests(unittest.TestCase):
    def test_runtime_version_matches_project_metadata(self):
        metadata = (Path(__file__).parents[1] / "pyproject.toml").read_text(encoding="utf-8")
        version_match = re.search(r'(?m)^version\s*=\s*"([^"]+)"\s*$', metadata)

        self.assertIsNotNone(version_match)
        self.assertEqual(widget.APP_VERSION, version_match.group(1))

    def test_version_label_text_is_exact_and_derived_from_runtime_version(self):
        self.assertEqual(widget.VERSION_LABEL_TEXT, f"v {widget.APP_VERSION}")
        self.assertEqual(widget.VERSION_LABEL_TEXT, "v 1.1.1")


class StatePersistenceTests(unittest.TestCase):
    def setUp(self):
        temp_root = Path(os.environ.get("CODEX_USAGE_WIDGET_TEST_ROOT", Path(__file__).parent))
        self.temp_dir = tempfile.TemporaryDirectory(dir=temp_root)
        self.addCleanup(self.temp_dir.cleanup)
        self.root = Path(self.temp_dir.name)

    def test_source_runs_keep_state_beside_the_script(self):
        with patch.object(widget.sys, "frozen", False, create=True), patch.object(widget, "SOURCE_STATE_PATH", self.root / "legacy.json"):
            self.assertEqual(widget.state_path(), self.root / "legacy.json")

    def test_packaged_runs_use_local_app_data_and_migrate_legacy_state(self):
        executable = self.root / "CodexUsageWidget.exe"
        legacy_path = executable.with_name("codex_usage_widget_state.json")
        legacy_path.write_text(json.dumps({"x": 100}), encoding="utf-8")
        local_app_data = self.root / "local-app-data"

        with (
            patch.object(widget.sys, "frozen", True, create=True),
            patch.object(widget.sys, "executable", str(executable)),
            patch.dict("os.environ", {"LOCALAPPDATA": str(local_app_data)}, clear=False),
        ):
            self.assertEqual(widget.load_state(), {"x": 100})
            self.assertEqual(
                json.loads((local_app_data / "CodexUsageWidget" / "codex_usage_widget_state.json").read_text(encoding="utf-8")),
                {"x": 100},
            )

    def test_save_state_replaces_file_without_leaving_a_temporary_file(self):
        path = self.root / "nested" / "state.json"

        self.assertTrue(widget.save_state({"x": 10}, path))

        self.assertEqual(json.loads(path.read_text(encoding="utf-8")), {"x": 10})
        self.assertEqual(list(path.parent.glob("*.tmp")), [])

    def test_failed_atomic_replace_keeps_existing_state_and_cleans_up(self):
        path = self.root / "state.json"
        path.write_text(json.dumps({"x": 10}), encoding="utf-8")

        with (
            patch.object(widget.os, "replace", side_effect=OSError("disk unavailable")),
            patch.object(widget, "write_diagnostic"),
        ):
            self.assertFalse(widget.save_state({"x": 20}, path))

        self.assertEqual(json.loads(path.read_text(encoding="utf-8")), {"x": 10})
        self.assertEqual(list(path.parent.glob("*.tmp")), [])

    def test_saved_geometry_round_trips_through_state(self):
        path = self.root / "state.json"
        geometry = {"x": 40, "y": 50, "width": 286, "height": 129, "scale": 0.68}

        self.assertTrue(widget.save_state(geometry, path))

        self.assertEqual(widget.geometry_from_state(widget.load_state(path)), geometry)

    def test_preferences_round_trip_without_losing_geometry_or_last_good(self):
        original = {
            "x": 100,
            "y": 200,
            "width": 420,
            "height": 305,
            "scale": 1.0,
            "last_good": {"x": 100, "y": 200, "width": 420, "height": 305, "scale": 1.0},
        }
        settings = widget.default_settings()
        settings["providers"]["codex"]["enabled"] = False
        settings["providers"]["antigravity"]["accent"] = "#aa33ff"

        saved = widget.state_with_settings(original, settings)
        restored = widget.settings_from_state(saved)

        self.assertEqual(widget.geometry_from_state(saved), widget.geometry_from_state(original))
        self.assertEqual(saved["last_good"], original["last_good"])
        self.assertFalse(restored["providers"]["codex"]["enabled"])
        self.assertEqual(restored["providers"]["antigravity"]["accent"], "#aa33ff")

    def test_missing_and_invalid_preferences_use_safe_defaults_per_field(self):
        self.assertEqual(widget.settings_from_state({}), widget.default_settings())
        invalid = {
            "auto_focus_view": "yes",
            "providers": {
                "codex": {"enabled": 1, "show_5h": False, "accent": "red"},
                "antigravity": {"show_weekly": "off", "accent": "#aabbcc"},
            },
        }

        settings = widget.normalize_settings(invalid)

        self.assertTrue(settings["auto_focus_view"])
        self.assertTrue(settings["providers"]["codex"]["enabled"])
        self.assertFalse(settings["providers"]["codex"]["show_5h"])
        self.assertEqual(settings["providers"]["codex"]["accent"], widget.CODEX_ACCENT)
        self.assertTrue(settings["providers"]["antigravity"]["show_weekly"])
        self.assertEqual(settings["providers"]["antigravity"]["accent"], "#aabbcc")

    def test_save_settings_merges_preferences_into_existing_state(self):
        settings = widget.default_settings()
        settings["auto_focus_view"] = False
        saved = []

        with (
            patch.object(widget, "load_state", return_value={"x": 12, "y": 34, "width": 420, "height": 305, "scale": 1.0}),
            patch.object(widget, "save_state", side_effect=lambda state: saved.append(state) or True),
        ):
            self.assertTrue(widget.save_settings(settings))

        self.assertEqual(len(saved), 1)
        self.assertEqual(saved[0]["x"], 12)
        self.assertFalse(saved[0]["settings"]["auto_focus_view"])

    def test_missing_or_corrupt_state_falls_back_to_empty_state(self):
        path = self.root / "state.json"
        self.assertEqual(widget.load_state(path), {})
        path.write_text("not json", encoding="utf-8")
        with patch.object(widget, "write_diagnostic"):
            self.assertEqual(widget.load_state(path), {})

    def test_inaccessible_state_path_falls_back_to_empty_state(self):
        with (
            patch.object(Path, "exists", side_effect=OSError("access denied")),
            patch.object(widget, "write_diagnostic"),
        ):
            self.assertEqual(widget.load_state(self.root / "state.json"), {})

    def test_invalid_geometry_is_rejected_before_clamping(self):
        malformed = {"x": 10, "y": 20, "width": 286, "height": 129, "scale": "0.68"}

        self.assertIsNone(widget.geometry_from_state(malformed))
        self.assertIsNone(widget.clamp_geometry_to_work_area(malformed, (0, 0, 1920, 1080)))

    def test_non_positive_dimensions_and_invalid_scale_are_rejected(self):
        for key, value in (
            ("width", 0),
            ("height", -1),
            ("scale", float("nan")),
            ("scale", 1.1),
            ("scale", 10**1000),
        ):
            geometry = {"x": 10, "y": 20, "width": 286, "height": 129, "scale": 0.68}
            geometry[key] = value

            self.assertIsNone(widget.geometry_from_state(geometry))

    def test_diagnostics_use_state_directory_and_omit_exception_messages(self):
        state_path = self.root / "local-app-data" / "CodexUsageWidget" / "state.json"
        secret = "usage-token-and-payload"

        with patch.object(widget, "state_path", return_value=state_path):
            self.assertTrue(widget.write_diagnostic("refresh", RuntimeError(secret), (state_path,)))

        log_path = state_path.with_name(widget.DIAGNOSTIC_LOG_NAME)
        contents = log_path.read_text(encoding="utf-8")
        self.assertIn("RuntimeError", contents)
        self.assertIn(str(state_path), contents)
        self.assertNotIn(secret, contents)
        self.assertNotIn("usage-token", contents)

    def test_diagnostics_rotate_at_256_kb_with_one_backup(self):
        state_path = self.root / "CodexUsageWidget" / "state.json"
        log_path = state_path.with_name(widget.DIAGNOSTIC_LOG_NAME)
        log_path.parent.mkdir(parents=True)
        log_path.write_bytes(b"x" * widget.DIAGNOSTIC_MAX_BYTES)

        with patch.object(widget, "state_path", return_value=state_path):
            self.assertTrue(widget.write_diagnostic("startup", ValueError("do not record this"), (state_path,)))

        self.assertTrue(log_path.exists())
        self.assertTrue(log_path.with_name(f"{log_path.name}.1").exists())
        self.assertLessEqual(log_path.stat().st_size, widget.DIAGNOSTIC_MAX_BYTES)
        self.assertEqual(log_path.with_name(f"{log_path.name}.1").read_bytes(), b"x" * widget.DIAGNOSTIC_MAX_BYTES)

    def test_apply_start_geometry_reclamps_old_190_height_position_near_bottom_edge(self):
        class GeometryRoot:
            def __init__(self):
                self.geometries = []

            def geometry(self, spec):
                self.geometries.append(spec)

        scale = widget.MIN_SCALE
        new_width = int(round(widget.BASE_WIDTH * scale))
        new_height = int(round(widget.BASE_HEIGHT * scale))
        old_height = int(round(190 * scale))
        saved_state = {
            "x": 1620,
            "y": 900,
            "width": new_width,
            "height": old_height,
            "scale": scale,
            "last_good": {
                "x": 1620,
                "y": 900,
                "width": new_width,
                "height": old_height,
                "scale": scale,
            },
        }
        work_area = (0, 0, 1920, 1040)

        usage_widget = widget.UsageWidget.__new__(widget.UsageWidget)
        usage_widget.root = GeometryRoot()
        usage_widget.scale = scale
        usage_widget.width = new_width
        usage_widget.height = new_height

        saved_calls = []
        with (
            patch.object(widget, "load_state", return_value=saved_state),
            patch.object(widget, "work_area_for_point", return_value=work_area),
            patch.object(widget, "save_state", side_effect=lambda payload: saved_calls.append(payload) or True),
        ):
            usage_widget.apply_start_geometry()

        expected_y = work_area[3] - new_height
        self.assertLess(expected_y, 900)
        self.assertEqual(usage_widget.root.geometries, [f"{new_width}x{new_height}+1620+{expected_y}"])
        self.assertEqual(len(saved_calls), 1)
        self.assertEqual(saved_calls[0]["width"], new_width)
        self.assertEqual(saved_calls[0]["height"], new_height)
        self.assertEqual(saved_calls[0]["y"], expected_y)
        self.assertEqual(saved_calls[0]["x"], 1620)


class SingleInstanceLockTests(unittest.TestCase):
    class FakeKernel32:
        def __init__(self, last_error=0, handle=1234):
            self.last_error = last_error
            self.handle = handle
            self.created = []
            self.released = []
            self.closed = []

        def CreateMutexW(self, security_attributes, initially_owned, name):
            self.created.append((security_attributes, initially_owned, name))
            return self.handle

        def GetLastError(self):
            return self.last_error

        def ReleaseMutex(self, handle):
            self.released.append(handle)
            return 1

        def CloseHandle(self, handle):
            self.closed.append(handle)
            return 1

    class SingleInstanceLockProbe:
        def __init__(self):
            self.releases = 0

        def release(self):
            self.releases += 1

    def test_first_instance_acquires_and_releases_named_mutex(self):
        kernel32 = self.FakeKernel32()

        with patch.object(widget, "kernel32", kernel32):
            instance_lock = widget.acquire_instance_lock()
            instance_lock.release()

        self.assertIsNotNone(instance_lock)
        self.assertEqual(kernel32.created, [(None, True, widget.INSTANCE_MUTEX_NAME)])
        self.assertEqual(kernel32.released, [kernel32.handle])
        self.assertEqual(kernel32.closed, [kernel32.handle])

    def test_second_instance_closes_existing_mutex_handle_and_exits_quietly(self):
        kernel32 = self.FakeKernel32(last_error=widget.ERROR_ALREADY_EXISTS, handle=5678)

        with patch.object(widget, "kernel32", kernel32):
            self.assertIsNone(widget.acquire_instance_lock())

        self.assertEqual(kernel32.released, [])
        self.assertEqual(kernel32.closed, [kernel32.handle])

    def test_main_returns_without_starting_a_second_instance(self):
        with (
            patch.object(widget, "acquire_instance_lock", return_value=None),
            patch.object(widget, "UsageWidget") as usage_widget,
        ):
            self.assertIsNone(widget.main([]))

        usage_widget.assert_not_called()

    def test_main_releases_lock_after_widget_closes(self):
        instance_lock = self.SingleInstanceLockProbe()

        class WidgetProbe:
            def run(self):
                return None

        with (
            patch.object(widget, "acquire_instance_lock", return_value=instance_lock),
            patch.object(widget, "UsageWidget", return_value=WidgetProbe()),
        ):
            widget.main([])

        self.assertEqual(instance_lock.releases, 1)

    def test_main_releases_lock_when_widget_startup_fails(self):
        instance_lock = self.SingleInstanceLockProbe()

        with (
            patch.object(widget, "acquire_instance_lock", return_value=instance_lock),
            patch.object(widget, "UsageWidget", side_effect=RuntimeError("Tk unavailable")),
        ):
            with self.assertRaisesRegex(RuntimeError, "Tk unavailable"):
                widget.main([])

        self.assertEqual(instance_lock.releases, 1)


class FocusDetectionTests(unittest.TestCase):
    def test_focused_provider_identifies_codex_chatgpt_antigravity_and_unrelated_apps(self):
        cases = (
            ("Codex — Project", "", "codex"),
            ("ChatGPT", "", "codex"),
            ("app.py — workspace — Antigravity", "", "antigravity"),
            ("Notepad", r"C:\Windows\notepad.exe", None),
        )
        for title, process_path, expected in cases:
            with self.subTest(title=title), patch.object(widget, "active_window_title", return_value=title), patch.object(
                widget, "active_process_path", return_value=process_path
            ):
                self.assertEqual(widget.focused_provider(), expected)

    def test_focused_provider_uses_process_path_when_title_is_unavailable(self):
        with (
            patch.object(widget, "active_window_title", return_value=""),
            patch.object(widget, "active_process_path", return_value=r"C:\Apps\Antigravity\antigravity.exe"),
        ):
            self.assertEqual(widget.focused_provider(), "antigravity")


    def test_normal_codex_title_is_checked_before_the_process_path(self):
        with (
            patch.object(widget, "active_window_title", return_value="Codex — Project"),
            patch.object(widget, "active_process_path", side_effect=PermissionError("access denied")) as process_path,
        ):
            self.assertTrue(widget.target_app_has_focus())
            self.assertTrue(widget.codex_has_focus())

        process_path.assert_not_called()

    def test_store_codex_title_is_accepted_when_package_name_changes(self):
        with (
            patch.object(widget, "active_window_title", return_value="ChatGPT Codex"),
            patch.object(widget, "active_process_path", side_effect=PermissionError("access denied")) as process_path,
        ):
            self.assertTrue(widget.target_app_has_focus())
            self.assertTrue(widget.codex_has_focus())

        process_path.assert_not_called()

    def test_store_package_marker_is_a_fallback_when_title_is_unavailable(self):
        with (
            patch.object(widget, "active_window_title", return_value=""),
            patch.object(
                widget,
                "active_process_path",
                return_value=r"C:\WindowsApps\OpenAI.Codex_1.2.3\ChatGPT.exe",
            ),
        ):
            self.assertTrue(widget.target_app_has_focus())
            self.assertTrue(widget.codex_has_focus())

    def test_codex_process_path_is_accepted_when_title_is_unavailable(self):
        with (
            patch.object(widget, "active_window_title", return_value=""),
            patch.object(
                widget,
                "active_process_path",
                return_value=r"C:\Program Files\WindowsApps\OpenAI.Codex_26.1120.6357.0_x64__2p2nqsd0c76g0\app\resources\codex.exe",
            ),
        ):
            self.assertTrue(widget.target_app_has_focus())

    def test_standalone_chatgpt_desktop_process_is_accepted(self):
        with (
            patch.object(widget, "active_window_title", return_value="New chat"),
            patch.object(
                widget,
                "active_process_path",
                return_value=r"C:\Program Files\ChatGPT\ChatGPT.exe",
            ),
        ):
            self.assertTrue(widget.target_app_has_focus())

    def test_chatgpt_title_fallback_is_accepted_when_process_path_fails(self):
        with (
            patch.object(widget, "active_window_title", return_value="ChatGPT"),
            patch.object(widget, "active_process_path", side_effect=PermissionError("access denied")) as process_path,
        ):
            self.assertTrue(widget.target_app_has_focus())

        process_path.assert_not_called()

    def test_antigravity_process_is_accepted(self):
        with (
            patch.object(widget, "active_window_title", return_value="Welcome"),
            patch.object(
                widget,
                "active_process_path",
                return_value=r"C:\Users\dmayh\AppData\Local\Programs\antigravity\Antigravity.exe",
            ),
        ):
            self.assertTrue(widget.target_app_has_focus())

    def test_antigravity_title_fallbacks_are_accepted_when_process_path_inaccessible(self):
        for title in (
            "Antigravity",
            "codex-usage-widget - Antigravity",
            "app.py — workspace — Antigravity [Administrator]",
        ):
            with self.subTest(title=title):
                with (
                    patch.object(widget, "active_window_title", return_value=title),
                    patch.object(widget, "active_process_path", return_value="") as process_path,
                ):
                    self.assertTrue(widget.target_app_has_focus())

                process_path.assert_not_called()

    def test_inaccessible_process_path_does_not_raise_for_an_unrelated_title(self):
        with (
            patch.object(widget, "active_window_title", return_value="Calculator"),
            patch.object(widget, "active_process_path", side_effect=PermissionError("access denied")),
        ):
            self.assertFalse(widget.target_app_has_focus())
            self.assertFalse(widget.codex_has_focus())

    def test_browser_tabs_and_unrelated_apps_are_rejected(self):
        cases = (
            ("ChatGPT - Google Chrome", r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
            ("Antigravity Docs - Edge", r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
            ("Antigravity - Google Chrome", r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
            ("Untitled - Notepad", r"C:\Windows\System32\notepad.exe"),
            ("codex-usage-widget - Visual Studio Code", r"C:\Users\dmayh\AppData\Local\Programs\Microsoft VS Code\Code.exe"),
            ("My Codex Notes", r"C:\Windows\explorer.exe"),
        )
        for title, proc_path in cases:
            with self.subTest(title=title, proc_path=proc_path):
                with (
                    patch.object(widget, "active_window_title", return_value=title),
                    patch.object(widget, "active_process_path", return_value=proc_path),
                ):
                    self.assertFalse(widget.target_app_has_focus())
                    self.assertFalse(widget.codex_has_focus())

    def test_focus_flag_override_disables_focus_filtering(self):
        with (
            patch.object(widget, "SHOW_ONLY_WHEN_CODEX_FOCUSED", False),
            patch.object(widget, "active_window_title", return_value="Calculator") as window_title,
            patch.object(widget, "active_process_path", return_value=r"C:\Windows\System32\calc.exe") as process_path,
        ):
            self.assertTrue(widget.target_app_has_focus())
            self.assertTrue(widget.codex_has_focus())

        window_title.assert_not_called()
        process_path.assert_not_called()

    def test_update_visibility_uses_target_app_has_focus(self):
        class StubRoot:
            def __init__(self, current_state):
                self._state = current_state
                self.actions = []
                self.after_calls = []

            def state(self):
                return self._state

            def withdraw(self):
                self._state = "withdrawn"
                self.actions.append("withdraw")

            def deiconify(self):
                self._state = "normal"
                self.actions.append("deiconify")

            def attributes(self, name, value):
                self.actions.append(("attributes", name, value))

            def after(self, delay, callback):
                self.after_calls.append((delay, callback))

        instance = widget.UsageWidget.__new__(widget.UsageWidget)
        instance.hidden_until = 0
        instance.hidden_for_hover = False
        instance.last_bounds = None
        instance.current_bounds = lambda: (0, 0, 100, 100)
        instance.cursor_inside_last_bounds = lambda: False

        instance.root = StubRoot("withdrawn")
        with patch.object(widget, "target_app_has_focus", return_value=True) as focus_check:
            instance.update_visibility()
        focus_check.assert_called_once_with()
        self.assertEqual(instance.root.actions, ["deiconify", ("attributes", "-topmost", True)])

        instance.root = StubRoot("normal")
        with patch.object(widget, "target_app_has_focus", return_value=False) as focus_check:
            instance.update_visibility()
        focus_check.assert_called_once_with()
        self.assertEqual(instance.root.actions, ["withdraw"])

    def test_focus_change_clears_manual_expansion_and_reflows_provider_view(self):
        class StubRoot:
            def state(self):
                return "normal"

            def after(self, _delay, _callback):
                pass

        instance = widget.UsageWidget.__new__(widget.UsageWidget)
        instance.root = StubRoot()
        instance.hidden_until = 0
        instance.hidden_for_hover = False
        instance.last_bounds = None
        instance.current_bounds = lambda: (0, 0, 100, 100)
        instance.cursor_inside_last_bounds = lambda: False
        instance.dragging = False
        instance.provider_widgets = {}
        instance.last_focused_provider = "codex"
        instance.expanded_provider = "antigravity"
        instance.apply_display_settings = Mock()

        with (
            patch.object(widget, "active_process_id", return_value=12345),
            patch.object(widget, "target_app_has_focus", return_value=True),
            patch.object(widget, "focused_provider", return_value="antigravity"),
        ):
            instance.update_visibility()

        self.assertEqual(instance.last_focused_provider, "antigravity")
        self.assertIsNone(instance.expanded_provider)
        instance.apply_display_settings.assert_called_once_with()

    def test_update_visibility_stays_visible_while_dragging_or_self_focused(self):
        class StubRoot:
            def __init__(self):
                self._state = "normal"
                self.actions = []
                self.after_calls = []

            def state(self):
                return self._state

            def withdraw(self):
                self._state = "withdrawn"
                self.actions.append("withdraw")

            def deiconify(self):
                self._state = "normal"
                self.actions.append("deiconify")

            def attributes(self, name, value):
                self.actions.append(("attributes", name, value))

            def after(self, delay, callback):
                self.after_calls.append((delay, callback))

        instance = widget.UsageWidget.__new__(widget.UsageWidget)
        instance.hidden_until = 0
        instance.hidden_for_hover = False
        instance.last_bounds = None
        instance.current_bounds = lambda: (0, 0, 100, 100)
        instance.cursor_inside_last_bounds = lambda: False

        instance.root = StubRoot()
        instance.dragging = True
        with patch.object(widget, "active_process_id", return_value=999999), patch.object(
            widget, "target_app_has_focus", return_value=False
        ):
            instance.update_visibility()
        self.assertEqual(instance.root.actions, [])

        instance.root = StubRoot()
        instance.dragging = False
        with patch.object(widget, "active_process_id", return_value=os.getpid()), patch.object(
            widget, "target_app_has_focus", return_value=False
        ):
            instance.update_visibility()
        self.assertEqual(instance.root.actions, [])

    def test_drag_lifecycle_toggles_dragging_and_uses_screen_coordinates(self):
        class StubRoot:
            def __init__(self):
                self.x = 100
                self.y = 200
                self.geometries = []

            def winfo_x(self):
                return self.x

            def winfo_y(self):
                return self.y

            def geometry(self, value):
                self.geometries.append(value)

        class StubEvent:
            def __init__(self, x, y, x_root, y_root):
                self.x = x
                self.y = y
                self.x_root = x_root
                self.y_root = y_root

        instance = widget.UsageWidget.__new__(widget.UsageWidget)
        instance.root = StubRoot()
        instance.width = 292
        instance.height = 212
        instance.scale = 0.7
        instance.dragging = False

        instance.start_drag(StubEvent(10, 15, 110, 215))
        self.assertTrue(instance.dragging)
        instance.drag(StubEvent(20, 25, 150, 265))
        self.assertEqual(instance.root.geometries, ["+140+250"])

        with patch.object(widget, "load_state", return_value={}), patch.object(widget, "save_state"):
            instance.save_position()
        self.assertFalse(instance.dragging)


class DisplayPlanTests(unittest.TestCase):
    def test_focus_collapses_only_the_inactive_provider_by_default(self):
        settings = widget.default_settings()

        self.assertEqual(
            widget.display_plan(settings, "codex", None),
            {"enabled": ["codex", "antigravity"], "collapsed": "antigravity"},
        )
        self.assertEqual(
            widget.display_plan(settings, "antigravity", None),
            {"enabled": ["codex", "antigravity"], "collapsed": "codex"},
        )

    def test_manual_expansion_disables_auto_collapse_until_caller_resets_it(self):
        settings = widget.default_settings()

        self.assertIsNone(widget.display_plan(settings, "codex", "antigravity")["collapsed"])
        self.assertEqual(widget.display_plan(settings, "antigravity", None)["collapsed"], "codex")

    def test_disabling_auto_focus_or_a_provider_never_collapses_the_remaining_view(self):
        settings = widget.default_settings()
        settings["auto_focus_view"] = False
        self.assertIsNone(widget.display_plan(settings, "codex", None)["collapsed"])

        settings["auto_focus_view"] = True
        settings["providers"]["codex"]["enabled"] = False
        plan = widget.display_plan(settings, "antigravity", None)
        self.assertEqual(plan, {"enabled": ["antigravity"], "collapsed": None})

        settings["providers"]["antigravity"]["enabled"] = False
        self.assertEqual(widget.display_plan(settings, "codex", None), {"enabled": [], "collapsed": None})


class UsageNormalizationTests(unittest.TestCase):
    def test_next_day_reset_shows_time_for_5h_and_date_for_weekly(self):
        reset = (datetime.now() + timedelta(days=1)).replace(hour=0, minute=30, second=0, microsecond=0)
        for value in (reset.astimezone().isoformat(), reset.timestamp(), int(reset.timestamp() * 1000)):
            for nested in (False, True):
                with self.subTest(value=value, nested=nested):
                    if nested:
                        data = {"limits": [{"window": "5h", "pct": 25, "resets_at": value}]}
                    else:
                        data = {"5h": {"pct": 25, "resets_at": value}}
                    data["7d"] = {"pct": 75, "resets_at": value}

                    usage = widget.normalize_usage(data)

                    self.assertEqual(usage["session_reset"], "12:30 AM")
                    self.assertEqual(usage["weekly_reset"], reset.strftime("%b %d").replace(" 0", " "))

    def test_utilization_is_shown_as_remaining_usage(self):
        usage = widget.normalize_usage(
            {
                "primary_window": {"pct": 25},
                "secondary_window": {"usage_percent": 75},
            }
        )

        self.assertEqual(usage["session_percent"], 75)
        self.assertEqual(usage["weekly_percent"], 25)

    def test_utilization_one_is_one_percent(self):
        usage = widget.normalize_usage(
            {
                "primary_window": {"pct": 1},
                "secondary_window": {"usage_percent": "1"},
            }
        )

        self.assertEqual(usage["session_percent"], 99)
        self.assertEqual(usage["weekly_percent"], 99)

    def test_explicit_fraction_values_are_converted_to_percentages(self):
        usage = widget.normalize_usage(
            {
                "primary_window": {"remaining_fraction": 0.25},
                "secondary_window": {"fraction_available": "0.375"},
            }
        )

        self.assertEqual(usage["session_percent"], 25)
        self.assertEqual(usage["weekly_percent"], 38)

    def test_malformed_usage_values_are_not_displayed_as_percentages(self):
        usage = widget.normalize_usage(
            {
                "primary_window": {"pct": "invalid"},
                "secondary_window": {"usage_percent": None},
            }
        )

        self.assertIsNone(usage["session_percent"])
        self.assertIsNone(usage["weekly_percent"])

    def test_out_of_range_usage_values_are_not_displayed_as_percentages(self):
        usage = widget.normalize_usage(
            {
                "primary_window": {"pct": 101},
                "secondary_window": {"fraction_remaining": 1.5},
            }
        )

        self.assertIsNone(usage["session_percent"])
        self.assertIsNone(usage["weekly_percent"])


class UsageLoadingTests(unittest.TestCase):
    def test_usage_command_prefers_path_before_uv_locations(self):
        with (
            patch.object(widget.sys, "platform", "win32"),
            patch.object(widget.shutil, "which", return_value="C:/path/codex-cli-usage.exe"),
        ):
            self.assertEqual(widget.find_usage_command(), "C:/path/codex-cli-usage.exe")

    def test_usage_command_finds_standard_windows_uv_tool_environment(self):
        temp_root = Path(os.environ.get("CODEX_USAGE_WIDGET_TEST_ROOT", Path(__file__).parent))
        with tempfile.TemporaryDirectory(dir=temp_root) as temp_dir:
            root = Path(temp_dir)
            command = (
                root
                / "AppData"
                / "Local"
                / "uv"
                / "tools"
                / "codex-cli-usage"
                / "Scripts"
                / "codex-cli-usage.exe"
            )
            command.parent.mkdir(parents=True)
            command.write_text("", encoding="utf-8")

            with (
                patch.object(widget.sys, "platform", "win32"),
                patch.object(widget.Path, "home", return_value=root),
                patch.dict(
                    "os.environ",
                    {
                        "APPDATA": str(root / "AppData" / "Roaming"),
                        "LOCALAPPDATA": str(root / "AppData" / "Local"),
                    },
                    clear=True,
                ),
                patch.object(widget.shutil, "which", return_value=None),
            ):
                self.assertEqual(widget.find_usage_command(), str(command))

    def test_usage_command_retries_once_after_timeout_with_ten_second_limit(self):
        command_result = widget.subprocess.CompletedProcess(
            args=["codex-cli-usage", "json"],
            returncode=0,
            stdout=json.dumps(
                {
                    "plan": "plus",
                    "5h": {"pct": 6},
                    "7d": {"pct": 3},
                }
            ),
            stderr="",
        )

        with (
            patch.object(widget, "find_usage_command", return_value="codex-cli-usage"),
            patch.object(
                widget.subprocess,
                "run",
                side_effect=[widget.subprocess.TimeoutExpired("codex-cli-usage", 10), command_result],
            ) as run,
            patch.object(widget.time, "sleep") as sleep,
        ):
            usage = widget.load_usage()

        self.assertEqual(usage["session_percent"], 94)
        self.assertEqual(usage["weekly_percent"], 97)
        self.assertEqual(run.call_count, 2)
        self.assertEqual([call.kwargs["timeout"] for call in run.call_args_list], [10, 10])
        sleep.assert_called_once_with(widget.REFRESH_RETRY_SECONDS)

    def test_usage_command_does_not_retry_more_than_once(self):
        timeout = widget.subprocess.TimeoutExpired("codex-cli-usage", 10)

        with (
            patch.object(widget, "find_usage_command", return_value="codex-cli-usage"),
            patch.object(widget.subprocess, "run", side_effect=[timeout, timeout]) as run,
            patch.object(widget.time, "sleep") as sleep,
        ):
            with self.assertRaises(widget.subprocess.TimeoutExpired):
                widget.load_usage()

        self.assertEqual(run.call_count, 2)
        sleep.assert_called_once_with(widget.REFRESH_RETRY_SECONDS)

    def test_usage_command_gets_usable_network_environment(self):
        command_result = widget.subprocess.CompletedProcess(
            args=["codex-cli-usage", "json"],
            returncode=0,
            stdout=json.dumps(
                {
                    "plan": "plus",
                    "5h": {"pct": 6, "resets_at": "2026-09-08T20:57:11+00:00"},
                    "7d": {"pct": 3, "resets_at": "2026-09-15T10:47:10+00:00"},
                }
            ),
            stderr="",
        )

        with (
            patch.dict(
                "os.environ",
                {
                    "HTTP_PROXY": "http://127.0.0.1:9",
                    "HTTPS_PROXY": "http://127.0.0.1:9",
                    "ALL_PROXY": "http://127.0.0.1:9",
                },
                clear=True,
            ),
            patch.object(socket, "create_connection", side_effect=OSError("connection refused")),
            patch.object(widget, "find_ssl_cert_file", return_value=Path(__file__)),
            patch.object(widget.shutil, "which", return_value="codex-cli-usage"),
            patch.object(widget.subprocess, "run", return_value=command_result) as run,
        ):
            usage = widget.load_usage()

        self.assertEqual(usage["session_percent"], 94)
        self.assertEqual(usage["weekly_percent"], 97)
        environment = run.call_args.kwargs["env"]
        self.assertNotIn("HTTP_PROXY", environment)
        self.assertNotIn("HTTPS_PROXY", environment)
        self.assertNotIn("ALL_PROXY", environment)
        self.assertEqual(environment["SSL_CERT_FILE"], str(Path(__file__)))


class AntigravityUsageNormalizationTests(unittest.TestCase):
    def test_agy_schema_selects_gemini_group_and_normalizes_buckets(self):
        session_reset = (datetime.now() + timedelta(hours=5)).replace(second=0, microsecond=0)
        weekly_reset = (datetime.now() + timedelta(days=5)).replace(second=0, microsecond=0)
        usage = widget.normalize_antigravity_usage(
            {
                "conversation_id": "",
                "status": "SUCCESS",
                "command": {
                    "name": "usage",
                    "data": {
                        "groups": [
                            {
                                "name": "Claude and GPT models",
                                "buckets": [
                                    {
                                        "id": "3p-weekly",
                                        "name": "Weekly Limit Remaining",
                                        "window": "weekly",
                                        "remaining_fraction": 0.12,
                                        "reset_time": "1970-01-01T00:00:00Z",
                                    },
                                    {
                                        "id": "3p-5h",
                                        "name": "Five Hour Limit Remaining",
                                        "window": "5h",
                                        "remaining_fraction": 0.25,
                                        "reset_time": "1970-01-01T00:00:00Z",
                                    },
                                ],
                            },
                            {
                                "name": "Gemini Models",
                                "buckets": [
                                    {
                                        "id": "gemini-weekly",
                                        "name": "Weekly Limit Remaining",
                                        "window": "weekly",
                                        "remaining_fraction": 0.9092128276824951,
                                        "reset_time": weekly_reset.astimezone().isoformat(),
                                    },
                                    {
                                        "id": "gemini-5h",
                                        "name": "Five Hour Limit Remaining",
                                        "window": "5h",
                                        "remaining_fraction": 0.7136967182159424,
                                        "reset_time": session_reset.astimezone().isoformat(),
                                    },
                                ],
                            },
                        ]
                    },
                },
            }
        )

        self.assertEqual(usage["plan"], "")
        self.assertEqual(usage["session_percent"], 71)
        self.assertEqual(usage["session_reset"], session_reset.strftime("%I:%M %p").lstrip("0"))
        self.assertEqual(usage["weekly_percent"], 91)
        self.assertEqual(usage["weekly_reset"], weekly_reset.strftime("%b %d").replace(" 0", " "))

    def test_epoch_placeholder_timestamps_render_as_unavailable(self):
        usage = widget.normalize_antigravity_usage(
            {
                "command": {
                    "name": "usage",
                    "data": {
                        "groups": [
                            {
                                "name": "Claude and GPT models",
                                "buckets": [
                                    {
                                        "id": "3p-weekly",
                                        "name": "Weekly Limit Remaining",
                                        "window": "weekly",
                                        "remaining_fraction": 1,
                                        "reset_time": "1970-01-01T00:00:00Z",
                                    },
                                    {
                                        "id": "3p-5h",
                                        "name": "Five Hour Limit Remaining",
                                        "window": "5h",
                                        "remaining_fraction": 1,
                                        "reset_time": 0,
                                    },
                                ],
                            }
                        ]
                    },
                }
            }
        )

        self.assertEqual(usage["plan"], "")
        self.assertEqual(usage["session_percent"], 100)
        self.assertEqual(usage["session_reset"], "--")
        self.assertEqual(usage["weekly_percent"], 100)
        self.assertEqual(usage["weekly_reset"], "--")

    def test_unwrapped_groups_and_id_or_name_bucket_matching(self):
        session_reset = (datetime.now() + timedelta(hours=3)).replace(second=0, microsecond=0)
        weekly_reset = (datetime.now() + timedelta(days=4)).replace(second=0, microsecond=0)

        for payload in (
            {
                "plan": " pro ",
                "data": {
                    "groups": [
                        {
                            "name": "gemini",
                            "buckets": [
                                {
                                    "id": "short",
                                    "name": "Five Hour Limit Remaining",
                                    "remaining_fraction": 0.5,
                                    "reset_time": session_reset.astimezone().isoformat(),
                                },
                                {
                                    "id": "long-weekly",
                                    "name": "7d Limit",
                                    "remaining_fraction": 0,
                                    "reset_time": weekly_reset.astimezone().isoformat(),
                                },
                            ],
                        }
                    ]
                },
            },
            {
                "planType": "pro",
                "groups": [
                    {
                        "name": "Default Group",
                        "buckets": [
                            {
                                "id": "custom-5h",
                                "name": "Quota",
                                "remaining_fraction": 0.5,
                                "reset_time": session_reset.astimezone().isoformat(),
                            },
                            {
                                "id": "custom",
                                "name": "Weekly Quota",
                                "remaining_fraction": 0.0,
                                "reset_time": weekly_reset.astimezone().isoformat(),
                            },
                        ],
                    }
                ],
            },
        ):
            with self.subTest(payload=payload):
                usage = widget.normalize_antigravity_usage(payload)
                self.assertEqual(usage["plan"], "Pro")
                self.assertEqual(usage["session_percent"], 50)
                self.assertEqual(usage["session_reset"], session_reset.strftime("%I:%M %p").lstrip("0"))
                self.assertEqual(usage["weekly_percent"], 0)
                self.assertEqual(usage["weekly_reset"], weekly_reset.strftime("%b %d").replace(" 0", " "))

    def test_direct_codex_window_fallback_and_malformed_payloads(self):
        fallback = widget.normalize_antigravity_usage(
            {
                "planType": "ultra",
                "primary_window": {"pct": 20},
                "secondary_window": {"remaining_fraction": 0.75},
            }
        )
        self.assertEqual(fallback["plan"], "Ultra")
        self.assertEqual(fallback["session_percent"], 80)
        self.assertEqual(fallback["weekly_percent"], 75)

        malformed = widget.normalize_antigravity_usage(
            {
                "command": {
                    "data": {
                        "groups": [
                            "not-a-dict",
                            {
                                "name": "Gemini Models",
                                "buckets": [
                                    "not-a-dict",
                                    {"window": "5h", "remaining_fraction": 1.5, "reset_time": "1970-01-01T00:00:00Z"},
                                ],
                            },
                        ]
                    }
                }
            }
        )
        self.assertIsNone(malformed["session_percent"])
        self.assertEqual(malformed["session_reset"], "--")
        self.assertIsNone(malformed["weekly_percent"])
        self.assertEqual(malformed["weekly_reset"], "--")
        self.assertEqual(
            widget.normalize_antigravity_usage("invalid"),
            {
                "plan": "",
                "session_percent": None,
                "session_reset": "--",
                "weekly_percent": None,
                "weekly_reset": "--",
            },
        )


class AntigravityUsageLoadingTests(unittest.TestCase):
    def test_find_antigravity_command_prefers_path(self):
        with (
            patch.object(widget.sys, "platform", "win32"),
            patch.object(widget.shutil, "which", return_value=r"C:\Users\dmayh\AppData\Local\agy\bin\agy.exe"),
        ):
            self.assertEqual(
                widget.find_antigravity_command(), r"C:\Users\dmayh\AppData\Local\agy\bin\agy.exe"
            )

    def test_find_antigravity_command_prefers_localappdata_agy_bin(self):
        temp_root = Path(os.environ.get("CODEX_USAGE_WIDGET_TEST_ROOT", Path(__file__).parent))
        with tempfile.TemporaryDirectory(dir=temp_root) as temp_dir:
            root = Path(temp_dir)
            agy_exe = root / "AppData" / "Local" / "agy" / "bin" / "agy.exe"
            agy_exe.parent.mkdir(parents=True)
            agy_exe.write_text("", encoding="utf-8")
            local_bin_exe = root / ".local" / "bin" / "agy.exe"
            local_bin_exe.parent.mkdir(parents=True)
            local_bin_exe.write_text("", encoding="utf-8")

            with (
                patch.object(widget.sys, "platform", "win32"),
                patch.object(widget.Path, "home", return_value=root),
                patch.dict(
                    "os.environ",
                    {
                        "USERPROFILE": str(root),
                        "LOCALAPPDATA": str(root / "AppData" / "Local"),
                    },
                    clear=True,
                ),
                patch.object(widget.shutil, "which", return_value=None),
            ):
                self.assertEqual(widget.find_antigravity_command(), str(agy_exe))

    def test_find_antigravity_command_falls_back_to_user_local_bin_and_programs_antigravity(self):
        temp_root = Path(os.environ.get("CODEX_USAGE_WIDGET_TEST_ROOT", Path(__file__).parent))
        with tempfile.TemporaryDirectory(dir=temp_root) as temp_dir:
            root = Path(temp_dir)
            programs_exe = root / "AppData" / "Local" / "Programs" / "antigravity" / "bin" / "agy.exe"
            programs_exe.parent.mkdir(parents=True)
            programs_exe.write_text("", encoding="utf-8")

            with (
                patch.object(widget.sys, "platform", "win32"),
                patch.object(widget.Path, "home", return_value=root),
                patch.dict(
                    "os.environ",
                    {
                        "USERPROFILE": str(root),
                        "LOCALAPPDATA": str(root / "AppData" / "Local"),
                    },
                    clear=True,
                ),
                patch.object(widget.shutil, "which", return_value=None),
            ):
                self.assertEqual(widget.find_antigravity_command(), str(programs_exe))

                local_bin_exe = root / ".local" / "bin" / "agy.exe"
                local_bin_exe.parent.mkdir(parents=True)
                local_bin_exe.write_text("", encoding="utf-8")
                self.assertEqual(widget.find_antigravity_command(), str(local_bin_exe))

    def test_load_antigravity_usage_uses_agy_args_and_twenty_second_timeout_with_retry(self):
        self.assertEqual(widget.ANTIGRAVITY_COMMAND_NAME, "agy")
        self.assertEqual(widget.ANTIGRAVITY_COMMAND_ARGS, ("-p", "/usage", "--output-format", "json"))
        self.assertEqual(widget.ANTIGRAVITY_TIMEOUT_SECONDS, 20)

        bad_json = widget.subprocess.CompletedProcess(
            args=["agy", "-p", "/usage", "--output-format", "json"],
            returncode=0,
            stdout="not json",
            stderr="",
        )
        good_json = widget.subprocess.CompletedProcess(
            args=["agy", "-p", "/usage", "--output-format", "json"],
            returncode=0,
            stdout=json.dumps(
                {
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
                                            "window": "weekly",
                                            "remaining_fraction": 0.91,
                                            "reset_time": "2026-12-05T03:49:55Z",
                                        },
                                        {
                                            "id": "gemini-5h",
                                            "window": "5h",
                                            "remaining_fraction": 0.71,
                                            "reset_time": "2026-11-30T05:28:25Z",
                                        },
                                    ],
                                }
                            ]
                        },
                    },
                }
            ),
            stderr="",
        )

        with (
            patch.object(widget, "find_antigravity_command", return_value="agy"),
            patch.object(widget.subprocess, "run", side_effect=[bad_json, good_json]) as run,
            patch.object(widget.time, "sleep") as sleep,
        ):
            usage = widget.load_antigravity_usage()

        self.assertEqual(usage["plan"], "")
        self.assertEqual(usage["session_percent"], 71)
        self.assertEqual(usage["weekly_percent"], 91)
        self.assertEqual(run.call_count, 2)
        self.assertEqual(run.call_args_list[0].args[0], ["agy", "-p", "/usage", "--output-format", "json"])
        self.assertEqual([call.kwargs["timeout"] for call in run.call_args_list], [20, 20])
        sleep.assert_called_once_with(widget.REFRESH_RETRY_SECONDS)

    def test_load_antigravity_usage_falls_back_to_cache_and_raises_when_absent(self):
        temp_root = Path(os.environ.get("CODEX_USAGE_WIDGET_TEST_ROOT", Path(__file__).parent))
        with tempfile.TemporaryDirectory(dir=temp_root) as temp_dir:
            cache_path = Path(temp_dir) / "usage-limits.json"
            with (
                patch.object(widget, "find_antigravity_command", return_value=None),
                patch.object(widget, "ANTIGRAVITY_CACHE_PATH", cache_path),
            ):
                with self.assertRaisesRegex(
                    RuntimeError,
                    r"No Antigravity usage data yet\. Install the Antigravity CLI \(agy\), then run agy -p /usage --output-format json\.",
                ):
                    widget.load_antigravity_usage()

                cache_path.write_text(
                    json.dumps(
                        {
                            "planType": "pro",
                            "primary_window": {"remaining_fraction": 0.9},
                        }
                    ),
                    encoding="utf-8",
                )
                usage = widget.load_antigravity_usage()

        self.assertEqual(usage["plan"], "Pro")
        self.assertEqual(usage["session_percent"], 90)
        self.assertIsNone(usage["weekly_percent"])
        self.assertEqual(usage["weekly_reset"], "--")


class RefreshShutdownTests(unittest.TestCase):
    def test_refresh_failure_writes_bounded_diagnostic(self):
        class FakeRoot:
            def after(self, _delay, _callback):
                return None

        usage_widget = widget.UsageWidget.__new__(widget.UsageWidget)
        usage_widget.root = FakeRoot()
        usage_widget.closing = False
        state_path = Path("C:/Users/example/AppData/Local/CodexUsageWidget/state.json")
        failure = RuntimeError("usage payload must not be logged")
        ag_usage = {
            "plan": "Pro",
            "session_percent": 90,
            "session_reset": "5h 0m",
            "weekly_percent": None,
            "weekly_reset": "--",
        }

        with (
            patch.object(widget, "load_usage", side_effect=failure),
            patch.object(widget, "load_antigravity_usage", return_value=ag_usage),
            patch.object(widget, "state_path", return_value=state_path),
            patch.object(widget, "write_diagnostic") as write_diagnostic,
        ):
            usage_widget.refresh_worker()

        write_diagnostic.assert_called_once_with("refresh_codex", failure, (state_path,))

    def test_late_ui_callback_is_ignored_after_widget_closes(self):
        class FakeRoot:
            def after(self, _delay, callback):
                self.callback = callback

        usage_widget = widget.UsageWidget.__new__(widget.UsageWidget)
        usage_widget.root = FakeRoot()
        usage_widget.closing = False
        calls = []

        self.assertTrue(usage_widget.schedule_ui_callback(lambda: calls.append("called")))
        usage_widget.closing = True
        usage_widget.root.callback()

        self.assertEqual(calls, [])

    def test_scheduling_after_tk_shutdown_is_ignored(self):
        class ClosedRoot:
            def after(self, _delay, _callback):
                raise RuntimeError("main thread is not in main loop")

        usage_widget = widget.UsageWidget.__new__(widget.UsageWidget)
        usage_widget.root = ClosedRoot()
        usage_widget.closing = False

        self.assertFalse(usage_widget.schedule_ui_callback(lambda: None))


class FakeLabel:
    def __init__(self):
        self.text = None
        self.fg = None

    def configure(self, **kwargs):
        if "text" in kwargs:
            self.text = kwargs["text"]
        if "fg" in kwargs:
            self.fg = kwargs["fg"]


class DualProviderRefreshTests(unittest.TestCase):
    def _make_widget(self):
        usage_widget = widget.UsageWidget.__new__(widget.UsageWidget)
        usage_widget.closing = False
        usage_widget.refreshing = True
        usage_widget.last_codex_usage = None
        usage_widget.last_antigravity_usage = None
        usage_widget.last_usage = None
        usage_widget.codex_plan = FakeLabel()
        usage_widget.plan = usage_widget.codex_plan
        usage_widget.session_percent = FakeLabel()
        usage_widget.weekly_percent = FakeLabel()
        usage_widget.session_reset = FakeLabel()
        usage_widget.weekly_reset = FakeLabel()
        usage_widget.antigravity_plan = FakeLabel()
        usage_widget.antigravity_session_percent = FakeLabel()
        usage_widget.antigravity_weekly_percent = FakeLabel()
        usage_widget.antigravity_session_reset = FakeLabel()
        usage_widget.antigravity_weekly_reset = FakeLabel()
        usage_widget.status = FakeLabel()
        return usage_widget

    @staticmethod
    def _codex_payload():
        return {
            "plan": "Plus",
            "session_percent": 75,
            "session_reset": "2h 15m",
            "weekly_percent": 60,
            "weekly_reset": "3d 4h",
        }

    @staticmethod
    def _ag_payload():
        return {
            "plan": "Pro",
            "session_percent": 90,
            "session_reset": "5h 0m",
            "weekly_percent": None,
            "weekly_reset": "--",
        }

    def test_load_all_usage_runs_concurrently_and_returns_both_payloads(self):
        barrier = threading.Barrier(2, timeout=2.0)
        codex_usage = self._codex_payload()
        ag_usage = self._ag_payload()

        def fake_codex():
            barrier.wait()
            return codex_usage

        def fake_ag():
            barrier.wait()
            return ag_usage

        with (
            patch.object(widget, "load_usage", side_effect=fake_codex),
            patch.object(widget, "load_antigravity_usage", side_effect=fake_ag),
            patch.object(widget, "write_diagnostic") as write_diagnostic,
        ):
            results = widget.load_all_usage()

        self.assertEqual(
            results,
            {
                "codex": {"usage": codex_usage, "error": None},
                "antigravity": {"usage": ag_usage, "error": None},
            },
        )
        write_diagnostic.assert_not_called()

    def test_load_all_usage_isolates_codex_failure_and_logs_refresh_codex(self):
        state_path = Path("C:/Users/example/AppData/Local/CodexUsageWidget/state.json")
        failure = RuntimeError("secret codex error")
        ag_usage = self._ag_payload()

        with (
            patch.object(widget, "load_usage", side_effect=failure),
            patch.object(widget, "load_antigravity_usage", return_value=ag_usage),
            patch.object(widget, "state_path", return_value=state_path),
            patch.object(widget, "write_diagnostic") as write_diagnostic,
        ):
            results = widget.load_all_usage()

        self.assertIsNone(results["codex"]["usage"])
        self.assertIs(results["codex"]["error"], failure)
        self.assertEqual(results["antigravity"], {"usage": ag_usage, "error": None})
        write_diagnostic.assert_called_once_with("refresh_codex", failure, (state_path,))

    def test_load_all_usage_isolates_antigravity_failure_and_logs_refresh_antigravity(self):
        state_path = Path("C:/Users/example/AppData/Local/CodexUsageWidget/state.json")
        failure = RuntimeError("secret antigravity error")
        codex_usage = self._codex_payload()

        with (
            patch.object(widget, "load_usage", return_value=codex_usage),
            patch.object(widget, "load_antigravity_usage", side_effect=failure),
            patch.object(widget, "state_path", return_value=state_path),
            patch.object(widget, "write_diagnostic") as write_diagnostic,
        ):
            results = widget.load_all_usage()

        self.assertEqual(results["codex"], {"usage": codex_usage, "error": None})
        self.assertIsNone(results["antigravity"]["usage"])
        self.assertIs(results["antigravity"]["error"], failure)
        write_diagnostic.assert_called_once_with("refresh_antigravity", failure, (state_path,))

    def test_apply_all_usage_both_succeed(self):
        usage_widget = self._make_widget()
        codex_usage = self._codex_payload()
        ag_usage = self._ag_payload()

        class FixedDatetime:
            @classmethod
            def now(cls):
                return datetime(2026, 4, 1, 9, 5)

        with patch.object(widget, "datetime", FixedDatetime):
            usage_widget.apply_all_usage(
                {
                    "codex": {"usage": codex_usage, "error": None},
                    "antigravity": {"usage": ag_usage, "error": None},
                }
            )

        self.assertEqual(usage_widget.last_codex_usage, codex_usage)
        self.assertEqual(usage_widget.last_usage, codex_usage)
        self.assertEqual(usage_widget.last_antigravity_usage, ag_usage)
        self.assertEqual(usage_widget.codex_plan.text, "Plus")
        self.assertEqual(usage_widget.plan.text, "Plus")
        self.assertEqual(usage_widget.session_percent.text, "75%")
        self.assertEqual(usage_widget.session_reset.text, "2h 15m")
        self.assertEqual(usage_widget.weekly_percent.text, "60%")
        self.assertEqual(usage_widget.weekly_reset.text, "3d 4h")
        self.assertEqual(usage_widget.antigravity_plan.text, "Pro")
        self.assertEqual(usage_widget.antigravity_session_percent.text, "90%")
        self.assertEqual(usage_widget.antigravity_session_reset.text, "5h 0m")
        self.assertEqual(usage_widget.antigravity_weekly_percent.text, "--")
        self.assertEqual(usage_widget.antigravity_weekly_reset.text, "--")
        self.assertEqual(usage_widget.status.text, "Updated 9:05 AM")
        self.assertEqual(usage_widget.status.fg, widget.MUTED)

    def test_apply_all_usage_populates_numeric_antigravity_and_missing_codex_labels(self):
        usage_widget = self._make_widget()
        codex_usage = {
            "plan": "Team",
            "session_percent": None,
            "session_reset": None,
            "weekly_percent": 42,
            "weekly_reset": "2d 1h",
        }
        ag_usage = {
            "plan": "Ultra",
            "session_percent": 88,
            "session_reset": "4h 10m",
            "weekly_percent": 65,
            "weekly_reset": "5d 12h",
        }

        class FixedDatetime:
            @classmethod
            def now(cls):
                return datetime(2026, 4, 1, 10, 15)

        with patch.object(widget, "datetime", FixedDatetime):
            usage_widget.apply_all_usage(
                {
                    "codex": {"usage": codex_usage, "error": None},
                    "antigravity": {"usage": ag_usage, "error": None},
                }
            )

        self.assertEqual(usage_widget.codex_plan.text, "Team")
        self.assertEqual(usage_widget.session_percent.text, "--")
        self.assertEqual(usage_widget.session_reset.text, "--")
        self.assertEqual(usage_widget.weekly_percent.text, "42%")
        self.assertEqual(usage_widget.weekly_reset.text, "2d 1h")
        self.assertEqual(usage_widget.antigravity_plan.text, "Ultra")
        self.assertEqual(usage_widget.antigravity_session_percent.text, "88%")
        self.assertEqual(usage_widget.antigravity_session_reset.text, "4h 10m")
        self.assertEqual(usage_widget.antigravity_weekly_percent.text, "65%")
        self.assertEqual(usage_widget.antigravity_weekly_reset.text, "5d 12h")
        self.assertEqual(usage_widget.status.text, "Updated 10:15 AM")
        self.assertEqual(usage_widget.status.fg, widget.MUTED)

    def test_usage_widget_init_builds_stacked_layout_and_registers_all_labels_for_drag(self):
        created_labels = []
        canvas_items = []
        coordinate_calls = []

        class StubTk:
            def __init__(self):
                self.titles = []
                self.geometries = []

            def winfo_screenwidth(self):
                return 1920

            def winfo_x(self):
                return 0

            def winfo_y(self):
                return 0

            def title(self, text):
                self.titles.append(text)

            def resizable(self, *_args):
                pass

            def attributes(self, *_args):
                pass

            def overrideredirect(self, *_args):
                pass

            def configure(self, **_kwargs):
                pass

            def wm_attributes(self, *_args):
                pass

            def geometry(self, spec):
                self.geometries.append(spec)

            def bind_all(self, *_args):
                pass

            def protocol(self, *_args):
                pass

        class StubCanvas:
            def __init__(self, *_args, **_kwargs):
                self.bound_events = []

            def pack(self, **_kwargs):
                pass

            def configure(self, **_kwargs):
                pass

            def itemconfigure(self, *_args, **_kwargs):
                pass

            def coords(self, *_args, **_kwargs):
                coordinate_calls.append((_args, _kwargs))

            def create_polygon(self, *args, **kwargs):
                canvas_items.append(("polygon", args, kwargs))
                return len(canvas_items)

            def create_window(self, x, y, **kwargs):
                canvas_items.append(("window", (x, y), kwargs))
                return len(canvas_items)

            def create_rectangle(self, *args, **kwargs):
                canvas_items.append(("rectangle", args, kwargs))
                return len(canvas_items)

            def create_line(self, *args, **kwargs):
                canvas_items.append(("line", args, kwargs))
                return len(canvas_items)

            def bind(self, event, _handler):
                self.bound_events.append(event)

        class StubTkLabel:
            def __init__(self, *_args, **kwargs):
                self.kwargs = dict(kwargs)
                self.bound_events = []
                created_labels.append(self)

            def configure(self, **kwargs):
                self.kwargs.update(kwargs)

            def bind(self, event, _handler):
                self.bound_events.append(event)

        class StubButton:
            def __init__(self, *_args, **kwargs):
                self.kwargs = dict(kwargs)

            def configure(self, **kwargs):
                self.kwargs.update(kwargs)

        with (
            patch.object(widget, "Tk", StubTk),
            patch.object(widget, "Canvas", StubCanvas),
            patch.object(widget, "Label", StubTkLabel),
            patch.object(widget, "Button", StubButton),
            patch.object(widget, "load_state", return_value={}),
            patch.object(widget, "work_area_for_point", return_value=(0, 0, 1920, 1040)),
            patch.object(widget, "save_state", return_value=True),
        ):
            usage_widget = widget.UsageWidget()

        self.assertEqual(widget.BASE_WIDTH, 420)
        self.assertEqual(widget.BASE_HEIGHT, 305)
        self.assertEqual(widget.CODEX_ACCENT, "#4ade80")
        self.assertEqual(widget.ANTIGRAVITY_ACCENT, "#60a5fa")
        self.assertEqual(widget.DIVIDER, "#3a3d42")
        self.assertEqual(usage_widget.root.titles, ["Usage Limits"])
        self.assertEqual(usage_widget.title.kwargs["text"], "Usage Limits")
        self.assertIs(usage_widget.plan, usage_widget.codex_plan)
        self.assertEqual(usage_widget.session_percent.kwargs["fg"], widget.CODEX_ACCENT)
        self.assertEqual(usage_widget.weekly_percent.kwargs["fg"], widget.CODEX_ACCENT)
        self.assertEqual(usage_widget.antigravity_session_percent.kwargs["fg"], widget.ANTIGRAVITY_ACCENT)
        self.assertEqual(usage_widget.antigravity_weekly_percent.kwargs["fg"], widget.ANTIGRAVITY_ACCENT)
        self.assertEqual(len(usage_widget.drag_handles), len(created_labels))
        for label in created_labels:
            self.assertIn(label, usage_widget.drag_handles)
            self.assertIn("<ButtonPress-1>", label.bound_events)
        rectangles = [item for item in canvas_items if item[0] == "rectangle"]
        lines = [item for item in canvas_items if item[0] == "line"]
        fills = {r[2]["fill"] for r in rectangles}
        self.assertIn(widget.CODEX_ACCENT, fills)
        self.assertIn(widget.ANTIGRAVITY_ACCENT, fills)
        self.assertEqual([l[2]["fill"] for l in lines], [widget.DIVIDER])
        background_coords = next(args for args, _kwargs in coordinate_calls if args[0] == usage_widget.background_item)
        self.assertEqual(max(background_coords[2::2]), usage_widget.height - 2)

    def test_apply_all_usage_codex_only_ok_preserves_antigravity(self):
        usage_widget = self._make_widget()
        prior_ag = self._ag_payload()
        usage_widget.last_antigravity_usage = prior_ag
        codex_usage = self._codex_payload()

        class FixedDatetime:
            @classmethod
            def now(cls):
                return datetime(2026, 4, 1, 14, 30)

        with patch.object(widget, "datetime", FixedDatetime):
            usage_widget.apply_all_usage(
                {
                    "codex": {"usage": codex_usage, "error": None},
                    "antigravity": {"usage": None, "error": RuntimeError("ag failed")},
                }
            )

        self.assertEqual(usage_widget.last_codex_usage, codex_usage)
        self.assertEqual(usage_widget.last_usage, codex_usage)
        self.assertEqual(usage_widget.last_antigravity_usage, prior_ag)
        self.assertEqual(usage_widget.status.text, "Updated 2:30 PM\nAntigravity unavailable")
        self.assertEqual(usage_widget.status.fg, widget.ERROR)

    def test_apply_all_usage_antigravity_only_ok_preserves_codex(self):
        usage_widget = self._make_widget()
        prior_codex = self._codex_payload()
        usage_widget.last_codex_usage = prior_codex
        usage_widget.last_usage = prior_codex
        ag_usage = self._ag_payload()

        class FixedDatetime:
            @classmethod
            def now(cls):
                return datetime(2026, 4, 1, 8, 12)

        with patch.object(widget, "datetime", FixedDatetime):
            usage_widget.apply_all_usage(
                {
                    "codex": {"usage": None, "error": RuntimeError("codex failed")},
                    "antigravity": {"usage": ag_usage, "error": None},
                }
            )

        self.assertEqual(usage_widget.last_codex_usage, prior_codex)
        self.assertEqual(usage_widget.last_usage, prior_codex)
        self.assertEqual(usage_widget.last_antigravity_usage, ag_usage)
        self.assertEqual(usage_widget.status.text, "Updated 8:12 AM\nCodex unavailable")
        self.assertEqual(usage_widget.status.fg, widget.ERROR)

    def test_apply_all_usage_both_failed_with_and_without_cached_data(self):
        codex_err = TimeoutError("timed out")
        ag_err = RuntimeError("missing")

        usage_widget = self._make_widget()
        usage_widget.apply_all_usage(
            {
                "codex": {"usage": None, "error": codex_err},
                "antigravity": {"usage": None, "error": ag_err},
            }
        )
        self.assertEqual(usage_widget.status.text, "Could not load usage data.")
        self.assertEqual(usage_widget.status.fg, widget.ERROR)

        cached_ag_widget = self._make_widget()
        cached_ag_widget.last_antigravity_usage = self._ag_payload()
        cached_ag_widget.apply_all_usage(
            {
                "codex": {"usage": None, "error": codex_err},
                "antigravity": {"usage": None, "error": ag_err},
            }
        )
        self.assertEqual(cached_ag_widget.status.text, "Refresh failed\nlast data shown")
        self.assertEqual(cached_ag_widget.status.fg, widget.ERROR)

    def test_apply_usage_updates_codex_and_sets_updated_status(self):
        usage_widget = self._make_widget()
        codex_usage = self._codex_payload()

        class FixedDatetime:
            @classmethod
            def now(cls):
                return datetime(2026, 4, 1, 11, 5)

        with patch.object(widget, "datetime", FixedDatetime):
            usage_widget.apply_usage(codex_usage)

        self.assertEqual(usage_widget.last_codex_usage, codex_usage)
        self.assertEqual(usage_widget.last_usage, codex_usage)
        self.assertEqual(usage_widget.status.text, "Updated 11:05 AM")
        self.assertEqual(usage_widget.status.fg, widget.MUTED)

    def test_refresh_worker_dispatches_apply_all_usage_and_finish_refresh(self):
        class ImmediateRoot:
            def after(self, _delay, callback):
                callback()

        usage_widget = self._make_widget()
        usage_widget.root = ImmediateRoot()
        results = {
            "codex": {"usage": self._codex_payload(), "error": None},
            "antigravity": {"usage": self._ag_payload(), "error": None},
        }

        with (
            patch.object(widget, "load_all_usage", return_value=results),
            patch.object(usage_widget, "apply_all_usage") as apply_all,
        ):
            usage_widget.refresh_worker()

        apply_all.assert_called_once_with(results)
        self.assertFalse(usage_widget.refreshing)


if __name__ == "__main__":
    unittest.main()
