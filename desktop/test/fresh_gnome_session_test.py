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
    def test_x11_guest_disables_wayland_before_real_session_selection(self):
        import configparser
        for session, enabled in [("wayland", True), ("x11", False)]:
            with self.subTest(session=session):
                config = configparser.ConfigParser()
                config.read_string(vm.gdm_configuration("atom-ci", session))
                self.assertEqual(config.getboolean("daemon", "WaylandEnable"), enabled)
                self.assertTrue(config.getboolean("daemon", "AutomaticLoginEnable"))
                self.assertEqual(config.get("daemon", "AutomaticLogin"), "atom-ci")

    def test_foreign_session_or_account_cannot_change_the_owned_guest_configuration(self):
        for user, session in [("foreign", "x11"), ("atom-ci", "foreign"), ("atom-ci", "x11\nWaylandEnable=true")]:
            with self.subTest(user=user, session=session), self.assertRaises(AssertionError):
                vm.gdm_configuration(user, session)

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
    def test_actual_quit_default_action_is_requested_once_without_context_menu(self):
        requests = []
        control = fixtures.Node("Quit Ctrl+Q", "menu item")
        control.nActions = 2
        control.getName = lambda index: ["doDefault", "showContextMenu"][index]
        control.doAction = lambda index: requests.append(index) or True
        self.assertFalse(widgets.activate(control))
        self.assertEqual(requests, [])
        evidence = {}
        gui.activate_quit_menu(control, widgets, evidence)
        self.assertEqual(requests, [0])
        self.assertEqual(evidence["quit_action_requested"], "doDefault")
        self.assertEqual(evidence["quit_activation_requests"], 1)

    def test_refused_quit_default_action_is_never_retried(self):
        requests = []
        control = fixtures.Node("Quit Ctrl+Q", "menu item")
        control.nActions = 2
        control.getName = lambda index: ["doDefault", "click"][index]
        control.doAction = lambda index: requests.append(index) or False
        with self.assertRaisesRegex(RuntimeError, "refused activation"):
            gui.activate_quit_menu(control, widgets, {})
        self.assertEqual(requests, [0])

    def test_quit_menu_accepts_exact_command_with_or_without_its_accelerator(self):
        class API(fixtures.API): ROLE_MENU_ITEM = "menu item"
        for label in ["Quit", "Quit Ctrl+Q", "Quit\tCtrl+Q"]:
            with self.subTest(label=label):
                control = fixtures.Node(label, API.ROLE_MENU_ITEM)
                application = fixtures.Node("A.T.O.M", "application", [control])
                evidence = {}
                self.assertIs(gui.quit_menu_control(application, widgets, API, evidence), control)
                self.assertEqual(evidence["quit_menu_observations"][0]["ready_quit_controls"], 1)

    def test_quit_menu_rejects_near_names_wrong_roles_disabled_and_duplicates(self):
        class API(fixtures.API): ROLE_MENU_ITEM = "menu item"
        for controls in [[fixtures.Node("Quit and discard", API.ROLE_MENU_ITEM)],
                         [fixtures.Node("Quit Ctrl+W", API.ROLE_MENU_ITEM)],
                         [fixtures.Node("Quit Ctrl+Q", "button")],
                         [fixtures.Node("Quit Ctrl+Q", API.ROLE_MENU_ITEM, enabled=False)],
                         [fixtures.Node("Quit", API.ROLE_MENU_ITEM), fixtures.Node("Quit Ctrl+Q", API.ROLE_MENU_ITEM)]]:
            with self.subTest(labels=[node.name for node in controls]):
                application = fixtures.Node("A.T.O.M", "application", controls)
                evidence = {}
                self.assertIsNone(gui.quit_menu_control(application, widgets, API, evidence))
                gui.quit_menu_control(application, widgets, API, evidence)
                self.assertEqual(len(evidence["quit_menu_observations"]), 1)

    def test_quit_menu_survives_a_stale_read_without_requesting_any_action(self):
        class API(fixtures.API): ROLE_MENU_ITEM = "menu item"
        class Stale(fixtures.Node):
            def __getattribute__(self, name):
                if name == "name": raise RuntimeError("expired menu item")
                return super().__getattribute__(name)
        control = fixtures.Node("Quit Ctrl+Q", API.ROLE_MENU_ITEM)
        application = fixtures.Node("A.T.O.M", "application", [Stale("Quit", API.ROLE_MENU_ITEM), control])
        evidence = {}
        self.assertIs(gui.quit_menu_control(application, widgets, API, evidence), control)
        self.assertEqual(evidence["quit_menu_observations"][0]["quit_labels"], ["Quit Ctrl+Q"])

    def test_file_menu_uses_its_advertised_open_verb_once(self):
        requests = []
        control = fixtures.Node("File", "popup button", click=lambda: requests.append("open") or True)
        control.getName = lambda _index: "open"
        application = fixtures.Node("A.T.O.M", "application", [control])
        evidence = {}
        gui.open_file_menu(application, widgets, fixtures.API, evidence)
        self.assertEqual(requests, ["open"])
        self.assertEqual(evidence["file_menu"]["candidates"][0]["action_names"], ["open"])
        self.assertEqual(evidence["file_menu"]["activation_requests"], 1)

    def test_ambiguous_or_disabled_file_menu_never_requests_activation(self):
        for controls in [[fixtures.Node("File", "popup button", enabled=False)],
                         [fixtures.Node("File", "popup button"), fixtures.Node("File", "popup button")]]:
            evidence = {}
            with self.subTest(controls=len(controls)), self.assertRaisesRegex(AssertionError, "not uniquely ready"):
                gui.open_file_menu(fixtures.Node("A.T.O.M", "application", controls), widgets, fixtures.API, evidence)
            self.assertNotIn("activation_requests", evidence["file_menu"])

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

    def test_assistive_attribute_read_reveals_lazy_web_content_without_action(self):
        button = fixtures.Node("Run Sector", fixtures.API.ROLE_PUSH_BUTTON)
        frame = fixtures.Node("A.T.O.M", "frame")
        application = fixtures.Node("A.T.O.M", "application", [frame])
        calls = []
        def read_frame():
            calls.append("frame attributes")
            frame.children = [button]
            return ["private-attribute:never-retained"]
        application.getAttributes = lambda: calls.append("application attributes") or []
        frame.getAttributes = read_frame
        self.assertEqual(gui.workspace_buttons(application, widgets, fixtures.API), [])
        self.assertEqual(gui.observe_accessibility_attributes(application, widgets), 2)
        self.assertEqual(calls, ["application attributes", "frame attributes"])
        self.assertEqual(gui.workspace_buttons(application, widgets, fixtures.API), [button])

    def test_attribute_reads_are_bounded_and_tolerate_stale_observations(self):
        nodes = [fixtures.Node("", "panel") for _index in range(20)]
        application = fixtures.Node("A.T.O.M", "application", nodes)
        calls = []
        def stale(): raise RuntimeError("stale accessible")
        application.getAttributes = stale
        for index, node in enumerate(nodes):
            node.getAttributes = lambda index=index: calls.append(index) or []
        self.assertEqual(gui.observe_accessibility_attributes(application, widgets), 7)
        self.assertEqual(calls, list(range(7)))


if __name__ == "__main__":
    unittest.main()
