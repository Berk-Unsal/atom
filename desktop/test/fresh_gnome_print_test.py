import importlib.util
from pathlib import Path
import unittest
from types import SimpleNamespace
from unittest import mock

spec = importlib.util.spec_from_file_location("fresh_print", Path(__file__).with_name("fresh-gnome-print-cancel.py"))
driver = importlib.util.module_from_spec(spec)
spec.loader.exec_module(driver)
location_spec = importlib.util.spec_from_file_location("fresh_location", Path(__file__).with_name("fresh-gnome-open-location.py"))
location = importlib.util.module_from_spec(location_spec)
location_spec.loader.exec_module(location)
pixels_spec = importlib.util.spec_from_file_location("fresh_location_pixels", Path(__file__).with_name("fresh-gnome-location-pixels.py"))
pixels = importlib.util.module_from_spec(pixels_spec)
pixels_spec.loader.exec_module(pixels)


class TabletInputTest(unittest.TestCase):
    def test_same_header_caption_geometry_rejects_other_rows_and_ambiguous_cancel(self):
        words = [{"text": "Cancel", "left": 100, "top": 300, "width": 45, "height": 14},
                 {"text": "Open", "left": 400, "top": 300, "width": 35, "height": 14},
                 {"text": "project", "left": 500, "top": 300, "width": 50, "height": 14}]
        self.assertEqual(pixels.header_band(words, "Open A.T.O.M project", (1600, 1200)), (185, 280, 1600, 334))
        words[2]["top"] = 400
        self.assertIsNone(pixels.header_band(words, "Open A.T.O.M project", (1600, 1200)))
        words[2]["top"] = 300
        self.assertIsNone(pixels.header_band(words + [words[0]], "Open A.T.O.M project", (1600, 1200)))

    def test_observed_yaru_control_regions_are_bounded_and_ambiguity_is_retained(self):
        class Image:
            width = 200
            def __init__(self, boxes): self.boxes = boxes
            def getdata(self):
                return [(233, 84, 32) if any(left <= x < right and top <= y < bottom for left, top, right, bottom in self.boxes)
                        else (255, 255, 255) for y in range(60) for x in range(self.width)]
        first, second = (10, 10, 70, 40), (100, 10, 160, 40)
        self.assertEqual(pixels.orange_regions(Image([first])), [first])
        self.assertEqual(set(pixels.orange_regions(Image([first, second]))), {first, second})
        self.assertEqual(pixels.orange_regions(Image([(10, 10, 20, 20)])), [])

    def test_empty_or_incomplete_checked_label_sets_never_send_a_shortcut(self):
        calls, qmp = self.fixture()
        for labels in [{}, {"select": True}, {**location.location_labels("Open A.T.O.M project Cancel", "Open A.T.O.M project")}]:
            with self.assertRaises(AssertionError): location.send_checked_location(qmp, labels, "Open A.T.O.M project")
        self.assertEqual(calls, [])

    def test_incomplete_paint_is_observed_again_before_exactly_one_shortcut(self):
        captures = []; current = {"frame": 0}
        def capture(number):
            current["frame"] = number; captures.append(number); return Path("same-owned-frame.png")
        def observe(_png, _mode, **_kwargs):
            return "Open A.T.O.M project Cancel" + (" Select" if current["frame"] == 2 else "")
        calls, qmp = self.fixture()
        with mock.patch.object(location, "observe_location_text", side_effect=observe), mock.patch.object(location.time, "sleep"):
            receipt = location.wait_for_location(qmp, capture, "Open A.T.O.M project")
        self.assertEqual(captures, [1, 2]); self.assertEqual(len(calls), 1)
        self.assertEqual(receipt["observation"]["frames"], 2)
        self.assertTrue(all(receipt["observation"]["labels"].values()))

    def test_qmp_input_failure_is_fatal_without_another_frame_or_input(self):
        calls = []; captures = []
        def qmp(*args):
            calls.append(args); raise RuntimeError("QMP rejected input")
        with mock.patch.object(location, "observe_location_text", return_value="Open A.T.O.M project Cancel Select"), self.assertRaisesRegex(RuntimeError, "QMP rejected"):
            location.wait_for_location(qmp, lambda number: captures.append(number) or Path("frame.png"), "Open A.T.O.M project")
        self.assertEqual(captures, [1]); self.assertEqual(len(calls), 1)

    def test_location_layouts_observe_the_same_frame_before_one_input(self):
        seen = []
        def observe(png, mode):
            seen.append((png, mode))
            return "Open A.T.O.M project Cancel" + (" Select" if mode == 11 else "")
        calls, qmp = self.fixture()
        with mock.patch.object(location, "observe_location_text", side_effect=observe):
            location.observe_and_send_location(qmp, Path("one-owned-frame.png"), "Open A.T.O.M project")
        self.assertEqual(seen, [(Path("one-owned-frame.png"), 3), (Path("one-owned-frame.png"), 11)])
        self.assertEqual(len(calls), 1)

    def test_incomplete_layouts_are_not_combined_into_an_input_permission(self):
        calls, qmp = self.fixture()
        values = ["Open A.T.O.M project Cancel", "Select", "Open project Cancel Select"]
        with mock.patch.object(location, "observe_location_text", side_effect=values), self.assertRaisesRegex(RuntimeError, "Native Location label observations") as error:
            location.observe_and_send_location(qmp, Path("one-owned-frame.png"), "Open A.T.O.M project")
        self.assertEqual(calls, [])
        self.assertNotIn("one-owned-frame", str(error.exception))
        self.assertIn('"select": false', str(error.exception))

    def test_location_ocr_keeps_the_visible_orange_select_control(self):
        def observe(command, **_kwargs):
            # The retained X11 frame drops Select in sparse mode 11.
            text = "Open A.T.O.M project Cancel" + (" Select" if command[-1] == "3" else "")
            return SimpleNamespace(stdout=text)
        with mock.patch.object(location.subprocess, "run", side_effect=observe):
            text = location.observe_location_text(Path("owned-native-frame.png"))
        calls, qmp = self.fixture()
        location.send_location_shortcut(qmp, text, "Open A.T.O.M project")
        self.assertEqual(len(calls), 1)

    def test_location_shortcut_requires_the_actual_native_title_and_select_cancel_controls(self):
        calls, qmp = self.fixture()
        for title, observed in [("Open A.T.O.M project", "Open A.T.O.M project Select Cancel"),
                                ("Add A.T.O.M dataset pack", "Add A.T.O.M dataset pack Select Cancel")]:
            receipt = location.send_location_shortcut(qmp, observed, title)
            self.assertEqual(receipt, {"kind": "native-location", "input_requests": 1, "input_sent": True})
        self.assertEqual(len(calls), 2)
        self.assertEqual(calls[0], ("send-key", {"keys": [{"type": "qcode", "data": "ctrl"},
                                                         {"type": "qcode", "data": "l"}], "hold-time": 100}))

    def test_foreign_or_incomplete_chooser_labels_send_no_location_input(self):
        calls, qmp = self.fixture()
        for title, observed in [("Foreign", "Open A.T.O.M project Select Cancel"),
                                ("Open A.T.O.M project", "Open A.T.O.M project Cancel"),
                                ("Add A.T.O.M dataset pack", "Open A.T.O.M project Select Cancel")]:
            with self.assertRaises(AssertionError): location.send_location_shortcut(qmp, observed, title)
        self.assertEqual(calls, [])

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
