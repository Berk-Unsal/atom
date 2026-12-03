import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location("native_dialog_driver", Path(__file__).with_name("native-dialog-driver.py"))
driver = importlib.util.module_from_spec(spec)
spec.loader.exec_module(driver)


class API:
    STATE_SHOWING, STATE_ENABLED, STATE_SENSITIVE, STATE_EDITABLE, STATE_VISIBLE, STATE_DEFUNCT = range(6)
    ROLE_TEXT, ROLE_PUSH_BUTTON = "text", "button"
    ROLE_TABLE, ROLE_TREE_TABLE = "table", "tree table"


class Node:
    def __init__(self, name, children=(), pid=1, visible=True, role="dialog", refused=False):
        self.name, self.children, self.pid, self.visible, self.role = name, children, pid, visible, role
        self.refused, self.text, self.clicked = refused, "", False
        self.nActions = 1

    def __iter__(self): return iter(self.children)
    def get_process_id(self): return self.pid
    def clear_cache(self): pass
    def getState(self): return self
    def contains(self, _flag): return self.visible
    def getRole(self): return self.role
    def getRoleName(self): return self.role
    def queryEditableText(self): return self
    def queryText(self): return self
    @property
    def characterCount(self): return len(self.text)
    def setTextContents(self, text):
        if self.refused: return False
        self.text = text
        return True
    def getText(self, _start, _end): return self.text
    def queryAction(self): return self
    def getName(self, _index): return "click"
    def doAction(self, _index):
        self.clicked = True
        return True


class NativeDriverTest(unittest.TestCase):
    def test_transient_negative_child_count_does_not_break_accessibility_traversal(self):
        class ChangingTree(Node):
            def __len__(self): return -1
        current = Node("current row")
        root = ChangingTree("chooser", [current])
        with self.assertRaisesRegex(ValueError, "__len__"):
            list(root)
        self.assertEqual(list(driver.descendants(root)), [root, current])
        self.assertEqual(driver.snapshot(root), [{"name": "chooser", "role": "dialog"},
                                                 {"name": "current row", "role": "dialog"}])

    def test_negative_count_sequence_matches_actual_pyatspi_getitem_semantics(self):
        class StaleSequence:
            def __len__(self): return -1
            def __getitem__(self, index):
                if index >= -1: raise IndexError
                raise AssertionError("Stale children must not be requested")
        root = StaleSequence()
        with self.assertRaises(ValueError): list(root)
        self.assertEqual(list(driver.descendants(root)), [root])

    def test_gtk4_editable_full_text_uses_its_explicit_unicode_character_range(self):
        class GTK4Entry(Node):
            def __init__(self):
                super().__init__("Name:", role="text")
                self.reads = []
            def getText(self, start, end):
                self.reads.append((start, end))
                return self.text[max(0, start):max(0, end)]
        entry = GTK4Entry(); target = Path("/tmp/Çankaya Ağ Planı — çığ.json")
        entry.text = str(target)
        self.assertEqual(entry.getText(0, -1), "")
        self.assertTrue(driver.set_save_path(Node("Save", [entry]), target, API))
        self.assertEqual(entry.reads[-1], (0, len(str(target))))
        self.assertTrue(driver.select_open_path(Node("Open", [entry]), target, API))
        self.assertEqual(entry.reads[-1], (0, len(str(target))))

    def test_invalid_native_text_lengths_never_trigger_an_unbounded_read(self):
        for count in [-1, 16_385, "foreign"]:
            with self.subTest(count=count):
                node = Node("Name:")
                node.queryText = lambda count=count: type("Text", (), {"characterCount": count,
                    "getText": lambda *_args: self.fail("Invalid character count must not be read")})()
                with self.assertRaisesRegex(RuntimeError, "invalid character count"):
                    driver.entry_text(node)

    def test_explicit_menu_open_action_keeps_chooser_defaults_and_never_retries(self):
        control = Node("File")
        control.getName = lambda _index: "open"
        self.assertFalse(driver.activate(control))
        self.assertFalse(control.clicked)
        self.assertTrue(driver.activate(control, action_names=("open", "click", "activate", "press")))
        requests = []
        control.nActions = 2
        control.getName = lambda index: ["open", "click"][index]
        control.doAction = lambda index: requests.append(index) or False
        with self.assertRaisesRegex(RuntimeError, "refused activation"):
            driver.activate(control, action_names=("open", "click", "activate", "press"))
        self.assertEqual(requests, [0])

    def test_complete_click_precedes_an_enumerated_press_and_is_not_retried(self):
        class Actions(Node):
            nActions = 3
            def __init__(self, accepted=True):
                self.requests, self.accepted = [], accepted
            def getName(self, index): return ["press", "release", "click"][index]
            def doAction(self, index):
                self.requests.append(self.getName(index))
                return self.accepted
        control = Actions()
        self.assertTrue(driver.activate(control)); self.assertEqual(control.requests, ["click"])
        control = Actions(accepted=False)
        with self.assertRaisesRegex(RuntimeError, "refused activation"): driver.activate(control)
        self.assertEqual(control.requests, ["click"])

    def test_gtk4_sensitive_visible_controls_work_without_the_unpublished_enabled_flag(self):
        class GTK4Node(Node):
            def __init__(self, *args, flags=None, **kwargs):
                super().__init__(*args, **kwargs)
                self.flags = ({API.STATE_SHOWING, API.STATE_VISIBLE, API.STATE_SENSITIVE, API.STATE_EDITABLE}
                              if flags is None else flags)
            def contains(self, flag): return flag in self.flags
        entry = GTK4Node("Name:", role="text")
        cancel = GTK4Node("Cancel", role="button")
        dialog = GTK4Node("Save A.T.O.M project", [entry, cancel])
        application = GTK4Node("portal", [dialog], pid=42)
        self.assertFalse(driver.ready(entry, API))
        self.assertTrue(driver.gtk4_ready(entry, API))
        self.assertIsNone(driver.find_dialog([application], 42, dialog.name, API))
        self.assertIs(driver.find_dialog([application], 42, dialog.name, API, is_ready=driver.gtk4_ready), dialog)
        self.assertTrue(driver.set_save_path(dialog, Path("/tmp/Türkçe.pdf"), API, is_ready=driver.gtk4_ready))
        self.assertEqual(entry.text, "/tmp/Türkçe.pdf")
        self.assertEqual(driver.accept(dialog, "cancel", API, is_ready=driver.gtk4_ready), "Cancel")
        self.assertTrue(cancel.clicked)
        for absent in [API.STATE_SHOWING, API.STATE_VISIBLE, API.STATE_SENSITIVE]:
            flags = entry.flags - {absent}
            self.assertFalse(driver.gtk4_ready(GTK4Node("disabled", flags=flags), API))
        self.assertFalse(driver.gtk4_ready(GTK4Node("expired", flags=entry.flags | {API.STATE_DEFUNCT}), API))

    def test_open_navigates_the_visible_parent_folder_before_selecting_the_file(self):
        class FolderRow(Node):
            def doAction(self, _index):
                files.in_folder = True
                self.clicked = True
                return True
        class FileList(Node):
            nRows = 1
            in_folder = False
            selected = False
            def queryTable(self): return self
            def getAccessibleAt(self, _row, _column):
                return Node("cell", [Node("expected.json")]) if self.in_folder else folder
            def isRowSelected(self, _row): return self.selected
            def addRowSelection(self, _row): self.selected = True
        folder = FolderRow("cell", [Node("Documents")])
        files = FileList("Files", role="table")
        chooser = Node("chooser", [files]); target = Path("/tmp/Documents/expected.json")
        self.assertFalse(driver.select_open_path(chooser, target, API))
        self.assertTrue(folder.clicked)
        self.assertTrue(driver.select_open_path(chooser, target, API))

    def test_open_rechecks_file_identity_after_row_selection_changes(self):
        class FileList(Node):
            nRows = 1
            selected = False
            current_name = "expected.json"
            def queryTable(self): return self
            def getAccessibleAt(self, _row, _column): return Node("cell", [Node(self.current_name)])
            def isRowSelected(self, _row): return self.selected
            def addRowSelection(self, _row):
                self.selected = True
                self.current_name = "different.json"
        files = FileList("Files", role="table")
        self.assertFalse(driver.select_open_path(Node("chooser", [files]), Path("/tmp/expected.json"), API))

    def test_expired_children_do_not_destroy_the_owned_dialog_observation(self):
        class Expired(Node):
            def getRoleName(self): raise RuntimeError("Accessible no longer exists")
        root = Node("chooser", [Expired("old row"), Node("current row")])
        self.assertEqual(driver.snapshot(root), [{"name": "chooser", "role": "dialog"}, {"name": "current row", "role": "dialog"}])
    def test_accept_does_not_read_a_widget_after_its_action_destroys_it(self):
        class ClosingButton(Node):
            def __getattribute__(self, name):
                if name == "name" and object.__getattribute__(self, "clicked"):
                    raise RuntimeError("Accessible no longer exists")
                return super().__getattribute__(name)
        button = ClosingButton("_Cancel", role="button")
        self.assertEqual(driver.accept(Node("chooser", [button]), "cancel", API), "_Cancel")

    def test_only_the_exact_portal_pid_title_and_visible_dialog_is_selected(self):
        unrelated = Node("app", [Node("Save A.T.O.M project")], pid=9)
        hidden = Node("Save A.T.O.M project", visible=False)
        expected = Node("Save A.T.O.M project")
        owned = Node("portal", [hidden, Node("Another dialog"), expected], pid=42)
        self.assertIs(driver.find_dialog([unrelated, owned], 42, expected.name, API), expected)
        self.assertIsNone(driver.find_dialog([unrelated], 42, expected.name, API))

    def test_save_requires_a_single_editable_filename_and_verifies_native_readback(self):
        entry = Node("Name:", role="text")
        self.assertTrue(driver.set_save_path(Node("chooser", [entry]), Path("/tmp/Türkçe report.pdf"), API))
        self.assertEqual(entry.text, "/tmp/Türkçe report.pdf")
        with self.assertRaisesRegex(RuntimeError, "refused"):
            driver.set_save_path(Node("chooser", [Node("Name:", role="text", refused=True)]), Path("/tmp/report.pdf"), API)
        self.assertFalse(driver.set_save_path(Node("chooser", [Node("", role="text"), Node("", role="text")]), Path("/tmp/report.pdf"), API))

    def test_cancel_activates_only_the_enabled_cancel_button(self):
        save = Node("Save", role="button")
        disabled = Node("Cancel", role="button", visible=False)
        cancel = Node("_Cancel", role="button")
        self.assertEqual(driver.accept(Node("chooser", [save, disabled, cancel]), "cancel", API), "_Cancel")
        self.assertTrue(cancel.clicked)
        self.assertFalse(save.clicked or disabled.clicked)


if __name__ == "__main__":
    unittest.main()
