import importlib.util
from pathlib import Path
import unittest


def load(name, filename):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(filename))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


gui = load("fresh_gnome_gui", "fresh-gnome-gui.py")
widgets = load("native_widgets", "native-dialog-driver.py")


class API:
    STATE_SHOWING, STATE_ENABLED, STATE_SENSITIVE = range(3)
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
    def queryAction(self): return self
    def getName(self, _index): return "click"
    def doAction(self, _index): return self.click()


def state():
    return {"password_entry_write_requests": 0, "password_entry_updated": False,
            "ready_password_entry_counts": [], "ready_authenticate_counts": [], "authentication_submissions": 0}


class AuthenticationSequenceTest(unittest.TestCase):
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
        with self.assertRaisesRegex(RuntimeError, "refused text"):
            gui.advance_authentication(application, widgets, API, "fixture", evidence)
        gui.advance_authentication(application, widgets, API, "fixture", evidence)
        self.assertEqual(events, ["password"])
        self.assertFalse(evidence["password_entry_updated"])
        self.assertEqual(evidence["authentication_submissions"], 0)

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
