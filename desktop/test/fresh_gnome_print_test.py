import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location("fresh_print", Path(__file__).with_name("fresh-gnome-print-cancel.py"))
driver = importlib.util.module_from_spec(spec)
spec.loader.exec_module(driver)


class TabletInputTest(unittest.TestCase):
    def fixture(self, absolute=True):
        calls = []
        def qmp(command, arguments=None):
            calls.append((command, arguments))
            return [{"current": True, "absolute": absolute}] if command == "query-mice" else {}
        return calls, qmp

    def test_observed_point_maps_to_tablet_and_clicks_once(self):
        calls, qmp = self.fixture()
        driver.tablet_click(qmp, (1599, 1199))
        self.assertEqual(calls[1][1]["events"], [
            {"type": "abs", "data": {"axis": "x", "value": 32767}},
            {"type": "abs", "data": {"axis": "y", "value": 32767}},
            {"type": "btn", "data": {"button": "left", "down": True}}])
        self.assertEqual(calls[2][1]["events"], [{"type": "btn", "data": {"button": "left", "down": False}}])

    def test_outside_or_ambiguous_display_coordinates_send_no_input(self):
        for point in [(-1, 0), (1600, 0), (0, 1200), (1,), (1, 2, 3)]:
            calls, qmp = self.fixture()
            with self.assertRaises(AssertionError): driver.tablet_click(qmp, point)
            self.assertEqual(calls, [])

    def test_missing_current_absolute_tablet_sends_no_input(self):
        calls, qmp = self.fixture(absolute=False)
        with self.assertRaises(AssertionError): driver.tablet_click(qmp, (100, 100))
        self.assertEqual(calls, [("query-mice", None)])


if __name__ == "__main__":
    unittest.main()
