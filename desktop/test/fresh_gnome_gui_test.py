import importlib.util
import json
from pathlib import Path
import tempfile
import unittest


def load(name, filename):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(filename))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


gui = load("fresh_gnome_gui", "fresh-gnome-gui.py")
widgets = load("native_widgets", "native-dialog-driver.py")


class API:
    STATE_SHOWING, STATE_ENABLED, STATE_SENSITIVE, STATE_FOCUSED = range(4)
    ROLE_PASSWORD_TEXT, ROLE_PUSH_BUTTON = "password", "button"


class Node:
    def __init__(self, name, role, children=(), enabled=True, write=None, click=None):
        self.name, self.role, self.children, self.enabled = name, role, children, enabled
        self.write, self.click, self.nActions = write, click, 1
    def __iter__(self): return iter(self.children)
    def getRole(self): return self.role
    def getRoleName(self): return self.role
    def getState(self): return self
    def contains(self, flag): return self.enabled if flag == API.STATE_ENABLED else True
    def queryEditableText(self): return self
    def setTextContents(self, value): return self.write(value)
    def clear_cache(self): pass
    def get_process_id(self): return 42
    def queryComponent(self): return self
    def grabFocus(self): return True
    def queryAction(self): return self
    def getName(self, _index): return "click"
    def doAction(self, _index): return self.click()


def state():
    return {"password_entry_write_requests": 0, "password_entry_updated": False,
            "ready_password_entry_counts": [], "ready_authenticate_counts": [], "authentication_submissions": 0}


class AuthenticationSequenceTest(unittest.TestCase):
    def test_local_package_opens_once_after_the_real_software_overview_is_ready(self):
        class WarmAPI(API):
            ROLE_FRAME, ROLE_PANEL = "frame", "panel"
            STATE_VISIBLE, STATE_DEFUNCT = 4, 5
        class WarmNode(Node):
            def contains(self, flag): return self.enabled and flag != WarmAPI.STATE_DEFUNCT
        frame = WarmNode("Software", "frame")
        root = WarmNode("gnome-software", "application", [frame]); calls = []; evidence = {}
        self.assertFalse(gui.advance_package_open(root, widgets, WarmAPI, evidence, lambda: calls.append("open")))
        frame.children = [WarmNode("_Explore", "panel")]
        self.assertTrue(gui.advance_package_open(root, widgets, WarmAPI, evidence, lambda: calls.append("open")))
        self.assertTrue(gui.advance_package_open(root, widgets, WarmAPI, evidence, lambda: calls.append("replay")))
        self.assertEqual(calls, ["open"]); self.assertEqual(evidence["package_open_requests"], 1)

    def test_ambiguous_or_disabled_software_overviews_never_open_a_package(self):
        class WarmAPI(API):
            ROLE_FRAME, ROLE_PANEL = "frame", "panel"
            STATE_VISIBLE, STATE_DEFUNCT = 4, 5
        class WarmNode(Node):
            def contains(self, flag): return self.enabled and flag != WarmAPI.STATE_DEFUNCT
        for overviews in [[WarmNode("_Explore", "panel", enabled=False)],
                          [WarmNode("_Explore", "panel"), WarmNode("Explore", "panel")]]:
            root = WarmNode("gnome-software", "application", [WarmNode("Software", "frame", overviews)])
            self.assertFalse(gui.advance_package_open(root, widgets, WarmAPI, {}, lambda: self.fail("Ambiguous/unready view received an action")))

    def test_refused_local_package_open_is_not_replayed_as_an_accessibility_read(self):
        class WarmAPI(API):
            ROLE_FRAME, ROLE_PANEL = "frame", "panel"
            STATE_VISIBLE, STATE_DEFUNCT = 4, 5
        class WarmNode(Node):
            def contains(self, flag): return self.enabled and flag != WarmAPI.STATE_DEFUNCT
        root = WarmNode("gnome-software", "application", [WarmNode("Software", "frame", [WarmNode("_Explore", "panel")])])
        evidence = {}; calls = []
        def refused():
            calls.append("open")
            raise RuntimeError("native open failed")
        with self.assertRaises(gui.PackageOpenActionError): gui.advance_package_open(root, widgets, WarmAPI, evidence, refused)
        self.assertTrue(gui.advance_package_open(root, widgets, WarmAPI, evidence, refused))
        self.assertEqual(calls, ["open"])

    def test_software_install_search_covers_the_owned_scene_beyond_chooser_limits(self):
        install = Node("Install", API.ROLE_PUSH_BUTTON)
        software = Node("gnome-software", "application", [Node("", "panel") for _index in range(1000)] + [install])
        self.assertEqual(list(widgets.matching(software, lambda node: node.name == "Install")), [])
        self.assertEqual(gui.software_install_controls(software, widgets, API), [install])

    def test_software_client_observation_keeps_flags_and_omits_private_log_text(self):
        with tempfile.TemporaryDirectory() as temporary:
            file = Path(temporary) / "software.log"
            file.write_text("private-fixture-password PackageKit failed: no such file or directory")
            result = gui.software_log_observation(file, 0)
            self.assertEqual(result["launcher_exit_code"], 0)
            self.assertTrue(result["flags"]["packagekit_mentioned"])
            self.assertTrue(result["flags"]["missing_file"])
            self.assertNotIn("private", json.dumps(result))

    def fixture(self, immediate=True, accepted=True):
        events = []
        button = Node("Authenticate", API.ROLE_PUSH_BUTTON, enabled=False,
                      click=lambda: events.append("authenticate") or True)
        def write(_value):
            events.append("password")
            if immediate:
                button.enabled = True
            return accepted
        entry = Node("Password", API.ROLE_PASSWORD_TEXT, write=write)
        return Node("Authentication Required", "dialog", [entry, button]), button, events

    def test_fills_entry_before_waiting_for_initially_disabled_authenticate(self):
        application, _button, events = self.fixture()
        evidence = state()
        gui.advance_authentication(application, widgets, API, "fixture", evidence)
        self.assertEqual(events, ["password", "authenticate"])
        self.assertTrue(evidence["password_entry_updated"])
        self.assertEqual(evidence["authentication_submissions"], 1)
        gui.advance_authentication(application, widgets, API, "fixture", evidence)
        self.assertEqual(events, ["password", "authenticate"])

    def test_full_shell_scene_before_the_prompt_does_not_hide_authentication(self):
        application, _button, events = self.fixture()
        application.children = [Node("", "panel") for _index in range(1000)] + application.children
        self.assertEqual(list(widgets.matching(application, lambda node: node.getRole() == API.ROLE_PASSWORD_TEXT)), [])
        evidence = state()
        gui.advance_authentication(application, widgets, API, "fixture", evidence)
        self.assertEqual(events, ["password", "authenticate"])
        self.assertEqual(evidence["pre_write_auth_summaries"][0]["nodes_observed"], 1003)
        self.assertEqual(evidence["password_entry_write_requests"], 1)
        self.assertEqual(evidence["authentication_submissions"], 1)

    def test_observes_delayed_enable_without_rewriting_or_resubmitting(self):
        application, button, events = self.fixture(immediate=False)
        evidence = state()
        gui.advance_authentication(application, widgets, API, "fixture", evidence)
        self.assertEqual(events, ["password"])
        self.assertEqual(evidence["authentication_submissions"], 0)
        button.enabled = True
        gui.advance_authentication(application, widgets, API, "fixture", evidence)
        self.assertEqual(events, ["password", "authenticate"])
        self.assertEqual(evidence["ready_authenticate_counts"], [0, 1])

    def test_refused_write_is_not_replayed_or_submitted(self):
        application, _button, events = self.fixture(accepted=False)
        evidence = state()
        with self.assertRaisesRegex(gui.AuthenticationActionError, "refused text"):
            gui.advance_authentication(application, widgets, API, "fixture", evidence)
        gui.advance_authentication(application, widgets, API, "fixture", evidence)
        self.assertEqual(events, ["password"])
        self.assertFalse(evidence["password_entry_updated"])
        self.assertEqual(evidence["authentication_submissions"], 0)

    def test_actionless_native_button_uses_one_focused_keyboard_submission(self):
        application, button, events = self.fixture()
        button.nActions = 0
        evidence = state()
        submit = lambda pid: events.append("keyboard:" + str(pid))
        gui.advance_authentication(application, widgets, API, "fixture", evidence, submit_focused=submit)
        gui.advance_authentication(application, widgets, API, "fixture", evidence, submit_focused=submit)
        self.assertEqual(events, ["password", "keyboard:42"])
        self.assertEqual(evidence["authentication_action_names"], [])
        self.assertEqual(evidence["password_focus_requests"], 1)

    def test_failed_focus_never_requests_keyboard_input(self):
        application, button, events = self.fixture()
        button.nActions = 0
        application.children[0].grabFocus = lambda: False
        evidence = state()
        with self.assertRaisesRegex(gui.AuthenticationActionError, "refused focus"):
            gui.advance_authentication(application, widgets, API, "fixture", evidence, submit_focused=lambda _pid: self.fail("Unexpected input"))
        self.assertEqual(events, ["password"])

    def test_failed_keyboard_acknowledgement_is_not_replayed(self):
        application, button, events = self.fixture()
        button.nActions = 0
        evidence = state()
        def submit(_pid):
            events.append("keyboard")
            raise gui.AuthenticationActionError("Unacknowledged input")
        with self.assertRaisesRegex(gui.AuthenticationActionError, "keyboard submission failed"):
            gui.advance_authentication(application, widgets, API, "fixture", evidence, submit_focused=submit)
        gui.advance_authentication(application, widgets, API, "fixture", evidence, submit_focused=submit)
        self.assertEqual(events, ["password", "keyboard"])

    def test_focus_request_without_observed_focus_never_sends_input(self):
        application, button, events = self.fixture()
        button.nActions = 0
        entry = application.children[0]
        contains = entry.contains
        entry.contains = lambda flag: False if flag == API.STATE_FOCUSED else contains(flag)
        with self.assertRaisesRegex(gui.AuthenticationActionError, "not actually focused"):
            gui.advance_authentication(application, widgets, API, "fixture", state(), submit_focused=lambda _pid: self.fail("Unexpected input"))
        self.assertEqual(events, ["password"])

    def test_native_action_error_escapes_read_race_handling_without_replay(self):
        application, button, events = self.fixture()
        def fail(_index):
            events.append("refused action")
            raise RuntimeError("Native widget refused activation")
        button.doAction = fail
        evidence = state()
        with self.assertRaisesRegex(gui.AuthenticationActionError, "authentication action failed"):
            gui.advance_authentication(application, widgets, API, "fixture", evidence)
        gui.advance_authentication(application, widgets, API, "fixture", evidence)
        self.assertEqual(events, ["password", "refused action"])

    def test_ambiguous_entries_receive_no_password_or_submission(self):
        application, button, events = self.fixture()
        application.children.append(Node("Other Password", API.ROLE_PASSWORD_TEXT, write=lambda _value: self.fail("Unexpected write")))
        button.enabled = True
        evidence = state()
        gui.advance_authentication(application, widgets, API, "fixture", evidence)
        self.assertEqual(events, [])
        self.assertEqual(evidence["password_entry_write_requests"], 0)
        self.assertEqual(evidence["authentication_submissions"], 0)


if __name__ == "__main__":
    unittest.main()
