import importlib.util
import os
from pathlib import Path
import tempfile
import unittest


def module(name, filename):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(filename))
    loaded = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(loaded)
    return loaded


vm = module("fresh_vm_session", "fresh-gnome-vm.py")
gui = module("fresh_gui_launch", "fresh-gnome-gui.py")
widgets = module("fresh_native_widgets", "native-dialog-driver.py")
fixtures = module("fresh_gui_fixtures", "fresh_gnome_gui_test.py")


class DesktopSessionTest(unittest.TestCase):
    def environment(self):
        return {"DISPLAY": ":1", "WAYLAND_DISPLAY": "wayland-1", "XAUTHORITY": "/run/user/1001/gdm/Xauthority",
                "XDG_CURRENT_DESKTOP": "ubuntu:GNOME", "XDG_SESSION_TYPE": "tty"}

    def test_actual_display_and_authority_are_preserved_and_logind_type_wins(self):
        actual = vm.desktop_environment(self.environment(), 1001, "wayland")
        self.assertEqual(actual["DISPLAY"], ":1")
        self.assertEqual(actual["WAYLAND_DISPLAY"], "wayland-1")
        self.assertEqual(actual["XAUTHORITY"], "/run/user/1001/gdm/Xauthority")
        self.assertEqual(actual["XDG_SESSION_TYPE"], "wayland")
        self.assertEqual(actual["DBUS_SESSION_BUS_ADDRESS"], "unix:path=/run/user/1001/bus")

    def test_unrelated_environment_never_propagates(self):
        raw = {**self.environment(), "GITHUB_TOKEN": "fixture", "HOME": "/foreign", "PATH": "/foreign", "DBUS_SESSION_BUS_ADDRESS": "foreign"}
        actual = vm.desktop_environment(raw, 1001, "wayland")
        self.assertFalse({"GITHUB_TOKEN", "HOME", "PATH"} & actual.keys())
        self.assertEqual(actual["DBUS_SESSION_BUS_ADDRESS"], "unix:path=/run/user/1001/bus")

    def test_x11_drops_a_stale_wayland_display(self):
        actual = vm.desktop_environment(self.environment(), 1001, "x11")
        self.assertNotIn("WAYLAND_DISPLAY", actual)
        self.assertEqual(actual["XDG_SESSION_TYPE"], "x11")

    def test_missing_or_foreign_display_context_is_rejected(self):
        for changed in [{"WAYLAND_DISPLAY": ""}, {"WAYLAND_DISPLAY": "/run/user/2000/wayland-0"},
                        {"XAUTHORITY": "/run/user/2000/Xauthority"}, {"DISPLAY": "foreign:0"}]:
            with self.subTest(changed=changed), self.assertRaises(AssertionError):
                vm.desktop_environment({**self.environment(), **changed}, 1001, "wayland")


class DesktopLaunchTest(unittest.TestCase):
    def test_normal_launch_has_no_flags_and_child_output_stays_private(self):
        calls = []
        class Entry:
            def launch(self, *args):
                calls.append(args)
                os.write(1, b"child stdout\n"); os.write(2, b"child stderr\n")
                return True
        before = [(os.fstat(number).st_dev, os.fstat(number).st_ino) for number in (1, 2)]
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / "launch.log"
            self.assertTrue(gui.launch_desktop_entry(Entry(), output))
            self.assertEqual(calls, [([], None)])
            self.assertEqual(output.read_text(), "child stdout\nchild stderr\n")
            self.assertEqual(output.stat().st_mode & 0o777, 0o600)
        self.assertEqual(before, [(os.fstat(number).st_dev, os.fstat(number).st_ino) for number in (1, 2)])

    def test_launch_failure_restores_parent_streams(self):
        class Entry:
            def launch(self, *_args): raise RuntimeError("fixture launch failure")
        before = [(os.fstat(number).st_dev, os.fstat(number).st_ino) for number in (1, 2)]
        with tempfile.TemporaryDirectory() as temporary, self.assertRaisesRegex(RuntimeError, "fixture launch failure"):
            gui.launch_desktop_entry(Entry(), Path(temporary) / "launch.log")
        self.assertEqual(before, [(os.fstat(number).st_dev, os.fstat(number).st_ino) for number in (1, 2)])

    def test_full_workspace_search_extends_beyond_file_chooser_scene_budget(self):
        button = fixtures.Node("Run Sector", fixtures.API.ROLE_PUSH_BUTTON)
        application = fixtures.Node("A.T.O.M", "application", [fixtures.Node("", "panel") for _index in range(1000)] + [button])
        self.assertEqual(list(widgets.matching(application, lambda node: node.name == "Run Sector")), [])
        self.assertEqual(gui.workspace_buttons(application, widgets, fixtures.API), [button])


if __name__ == "__main__":
    unittest.main()
