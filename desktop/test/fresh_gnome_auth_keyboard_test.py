import importlib.util
import json
import os
from pathlib import Path
import tempfile
import threading
from types import SimpleNamespace
import unittest
from unittest import mock

spec = importlib.util.spec_from_file_location("fresh_vm", Path(__file__).with_name("fresh-gnome-vm.py"))
vm = importlib.util.module_from_spec(spec)
spec.loader.exec_module(vm)


class NativeAuthenticationKeyboardTest(unittest.TestCase):
    def exercise(self, *, valid_nonce=True, labels=True, size=(1600, 1200)):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            request = root / "authentication-enter-request.json"
            request.write_text(json.dumps({"nonce": "owned" if valid_nonce else "foreign", "kind": "authentication-enter", "pid": 42, "entry_focused": True}))
            request.chmod(0o600)
            calls = []
            def qmp(command, args=None):
                calls.append((command, args))
                return {"name": "atom-fresh-gnome-owned"} if command == "query-name" else {}
            owner = SimpleNamespace(uid=os.getuid(), marker="owned", transport=root, qmp=qmp)
            image = SimpleNamespace(size=size, save=lambda _file: None)
            pil = SimpleNamespace(Image=SimpleNamespace(open=lambda _file: image))
            text = "Authentication Required Authenticate Cancel atom-ci untrusted software" if labels else "Run Sector"
            receipt = {}
            with mock.patch.dict("sys.modules", {"PIL": pil}), mock.patch.object(vm, "run", return_value=SimpleNamespace(stdout=text)):
                vm.Guest.authentication_keyboard(owner, root, threading.Event(), receipt)
            reply = json.loads((root / "authentication-enter-reply.json").read_text())
            self.assertEqual(reply["nonce"], "owned")
            self.assertEqual((root / "authentication-enter-reply.json").stat().st_mode & 0o777, 0o600)
            return calls, receipt

    def test_valid_focused_request_and_native_frame_send_one_enter(self):
        calls, result = self.exercise()
        inputs = [args for command, args in calls if command == "send-key"]
        self.assertEqual(inputs, [{"keys": [{"type": "qcode", "data": "ret"}], "hold-time": 100}])
        self.assertTrue(result["input_sent"])
        self.assertEqual(result["input_requests"], 1)

    def test_foreign_request_sends_no_input(self):
        calls, result = self.exercise(valid_nonce=False)
        self.assertEqual(calls, [])
        self.assertFalse(result["input_sent"])
        self.assertEqual(result["stage"], "request identity")

    def test_unrelated_surface_sends_no_input(self):
        calls, result = self.exercise(labels=False)
        self.assertFalse(any(command == "send-key" for command, _args in calls))
        self.assertEqual(result["input_requests"], 0)
        self.assertEqual(result["stage"], "native authentication labels")

    def test_wrong_display_geometry_sends_no_input(self):
        calls, result = self.exercise(size=(1440, 900))
        self.assertFalse(any(command == "send-key" for command, _args in calls))
        self.assertEqual(result["input_requests"], 0)
        self.assertEqual(result["stage"], "display geometry")


if __name__ == "__main__":
    unittest.main()
