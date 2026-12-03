import importlib.util
import json
import os
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock


def module(name, filename):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(filename))
    loaded = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(loaded)
    return loaded


vm = module("fresh_vm_session", "fresh-gnome-vm.py")
gui = module("fresh_gui_launch", "fresh-gnome-gui.py")
widgets = module("fresh_native_widgets", "native-dialog-driver.py")
fixtures = module("fresh_gui_fixtures", "fresh_gnome_gui_test.py")
chooser = module("fresh_native_chooser", "fresh-gnome-file-dialog.py")


class NativeSaveObservationTest(unittest.TestCase):
    def test_gtk4_open_exposes_location_once_then_writes_and_observes_the_exact_path(self):
        dialog, data = self.fixture(); entry = dialog.children.pop()
        entry.name = "Location"; target = Path("/tmp/Çankaya çığ.atom-project.json")
        calls = []; state = {}
        def shortcut(): calls.append("Ctrl+L")
        dialog.children = [fixtures.Node("selected folder", "table row")]
        for _index in range(2):
            self.assertFalse(chooser.advance_open_path(dialog, target, self.API, widgets, state, widgets.ready, shortcut))
        self.assertEqual(calls, ["Ctrl+L"])
        dialog.children.append(entry)
        self.assertFalse(chooser.advance_open_path(dialog, target, self.API, widgets, state, widgets.ready, shortcut))
        data["text"] = str(target)
        self.assertTrue(chooser.advance_open_path(dialog, target, self.API, widgets, state, widgets.ready, shortcut))
        self.assertEqual(data["writes"], [str(target)])
        self.assertEqual(state["location_shortcut_requests"], 1)

    def test_gtk4_open_refused_shortcut_is_not_replayed_and_ambiguous_entries_get_no_input(self):
        dialog, data = self.fixture(); entry = dialog.children[0]
        dialog.children = [fixtures.Node("file list", "list")]
        calls = []; state = {}
        def refused():
            calls.append("Ctrl+L")
            raise RuntimeError("native input failed")
        with self.assertRaisesRegex(chooser.ChooserActionError, "shortcut failed"):
            chooser.advance_open_path(dialog, Path("/tmp/p.json"), self.API, widgets, state, widgets.ready, refused)
        self.assertFalse(chooser.advance_open_path(dialog, Path("/tmp/p.json"), self.API, widgets, state, widgets.ready, refused))
        self.assertEqual(calls, ["Ctrl+L"])
        dialog.children = [entry, entry]
        self.assertFalse(chooser.advance_open_path(dialog, Path("/tmp/p.json"), self.API, widgets, {}, widgets.ready, refused))
        self.assertEqual(data["writes"], [])

    def test_gtk4_open_without_a_focused_owned_widget_sends_no_shortcut(self):
        dialog, _data = self.fixture(); dialog.children = []
        dialog.contains = lambda flag: flag != self.API.STATE_FOCUSED
        state = {}
        self.assertFalse(chooser.advance_open_path(dialog, Path("/tmp/p.json"), self.API, widgets, state, widgets.ready,
                                                  lambda: self.fail("Unfocused chooser must not receive input")))
        self.assertEqual(state, {})

    class API(fixtures.API):
        ROLE_TEXT, STATE_EDITABLE = "text", 5

    def fixture(self, accepted=True):
        data = {"text": "original filename", "writes": []}
        def write(value):
            data["writes"].append(value)
            return accepted
        entry = fixtures.Node("Name:", self.API.ROLE_TEXT, write=write)
        entry.queryText = lambda: SimpleNamespace(characterCount=len(data["text"]), getText=lambda *_args: data["text"])
        dialog = fixtures.Node("Save A.T.O.M project", "dialog", [entry])
        return dialog, data

    def test_delayed_native_text_is_observed_without_rewriting_or_early_acceptance(self):
        target = Path("/tmp/Çankaya çığ.atom-project.json")
        dialog, _data = self.fixture()
        with self.assertRaisesRegex(RuntimeError, "did not retain"):
            widgets.set_save_path(dialog, target, self.API)
        dialog, data = self.fixture()
        state = {}
        self.assertFalse(chooser.advance_save_path(dialog, target, self.API, widgets, state, widgets.ready))
        data["text"] = str(target)
        self.assertTrue(chooser.advance_save_path(dialog, target, self.API, widgets, state, widgets.ready))
        self.assertEqual(data["writes"], [str(target)])
        self.assertEqual(state["filename_write_requests"], 1)

    def test_fresh_save_observes_the_full_gtk4_editable_unicode_path(self):
        dialog, data = self.fixture(); target = Path("/tmp/Çankaya Ağ Planı — çığ.atom-project.json")
        entry = dialog.children[0]
        entry.setTextContents = lambda value: data.update(text=value) or True
        reads = []
        def read(start, end):
            reads.append((start, end))
            return data["text"][max(0, start):max(0, end)]
        entry.queryText = lambda: SimpleNamespace(characterCount=len(data["text"]), getText=read)
        self.assertTrue(chooser.advance_save_path(dialog, target, self.API, widgets, {}, widgets.ready))
        self.assertEqual(reads, [(0, len(str(target)))])

    def test_basename_alone_does_not_prove_the_requested_native_destination(self):
        target = Path("/tmp/Çankaya çığ.atom-project.json")
        dialog, data = self.fixture(); data["text"] = target.name
        state = {}
        for _index in range(2):
            self.assertFalse(chooser.advance_save_path(dialog, target, self.API, widgets, state, widgets.ready))
        self.assertEqual(data["writes"], [str(target)])
        self.assertEqual(state["filename_observations"], [{"matches_full_path": False, "matches_basename": True,
                                                         "empty": False, "characters": len(target.name)}])
        self.assertNotIn(target.name, json.dumps(state))

    def test_refused_native_write_is_not_replayed(self):
        dialog, data = self.fixture(accepted=False)
        state = {}; target = Path("/tmp/project.json")
        with self.assertRaisesRegex(chooser.ChooserActionError, "refused text"):
            chooser.advance_save_path(dialog, target, self.API, widgets, state, widgets.ready)
        self.assertFalse(chooser.advance_save_path(dialog, target, self.API, widgets, state, widgets.ready))
        self.assertEqual(data["writes"], [str(target)])

    def test_ambiguous_filename_controls_never_receive_input(self):
        dialog, data = self.fixture()
        dialog.children.append(dialog.children[0]); state = {}
        self.assertFalse(chooser.advance_save_path(dialog, Path("/tmp/project.json"), self.API, widgets, state, widgets.ready))
        self.assertEqual(data["writes"], [])
        self.assertNotIn("filename_write_requests", state)


class FunctionalFailureFrameTest(unittest.TestCase):
    def test_owned_vm_retains_a_failure_frame_when_the_previous_renderer_has_closed(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary); transport = root / "transport"; transport.mkdir()
            output = root / "output"; output.mkdir()
            receipt = output / "fresh-gnome-smoke.json"; receipt.write_text(json.dumps({"result": "FAIL"}))
            calls = []
            owner = SimpleNamespace(session_type="wayland", expected_session="wayland", transport=transport, share=root,
                                    uid=1001, user="atom-ci", port=45000, marker="fixture", desktop_environment={},
                                    qmp=lambda command, arguments: calls.append((command, arguments)))
            image = SimpleNamespace(save=lambda target: target.write_bytes(b"stub owned VM frame"))
            pil = SimpleNamespace(Image=SimpleNamespace(open=lambda _path: image))
            with mock.patch.object(vm, "run", return_value=SimpleNamespace(returncode=1)), mock.patch.object(vm, "OUTPUT", output), \
                    mock.patch.dict("sys.modules", {"PIL": pil}), self.assertRaisesRegex(AssertionError, "functional smoke failed"):
                vm.Guest.functional_smoke(owner)
            self.assertEqual(calls, [("screendump", {"filename": str(transport / "functional-failure.ppm")})])
            self.assertTrue((output / "fresh-gnome-smoke-failure.png").exists())
            self.assertTrue(json.loads(receipt.read_text())["failure_frame_captured"])
            owner.qmp = lambda *_args: self.fail("An earlier native failure frame must survive cleanup")
            with mock.patch.object(vm, "run", return_value=SimpleNamespace(returncode=1)), mock.patch.object(vm, "OUTPUT", output), \
                    self.assertRaisesRegex(AssertionError, "functional smoke failed"):
                vm.Guest.functional_smoke(owner)
            self.assertEqual((output / "fresh-gnome-smoke-failure.png").read_bytes(), b"stub owned VM frame")


class DesktopSessionTest(unittest.TestCase):
    def test_preparation_error_keeps_only_module_flags_and_bounded_service_facts(self):
        response = SimpleNamespace(returncode=1, stdout=json.dumps({"status": "error", "errors": [
            "scripts-user failed with private-fixture-password", "cc_package_update_upgrade_install failed"]}))
        data = vm.cloud_init_observation(response, "ActiveState=failed\nResult=exit-code\nExecMainStatus=1\nSecret=private-key\n")
        self.assertTrue(data["json_status_parsed"])
        self.assertTrue(data["user_scripts_mentioned"])
        self.assertTrue(data["package_stage_mentioned"])
        self.assertEqual(data["gdm_service"], {"ActiveState": "failed", "Result": "exit-code", "ExecMainStatus": "1"})
        self.assertNotIn("private", json.dumps(data))

    def test_unparsed_preparation_output_and_foreign_service_values_are_not_published(self):
        data = vm.cloud_init_observation(SimpleNamespace(returncode=255, stdout="private bootstrap output"),
                                         "ActiveState=arbitrary sensitive text\n")
        self.assertFalse(data["json_status_parsed"])
        self.assertEqual(data["exit_code"], 255)
        self.assertEqual(data["gdm_service"], {})
        self.assertNotIn("private", json.dumps(data))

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
