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
print_spec = importlib.util.spec_from_file_location("fresh_print_pixels", Path(__file__).with_name("fresh-gnome-print-pixels.py"))
print_pixels = importlib.util.module_from_spec(print_spec)
print_spec.loader.exec_module(print_pixels)
widgets_spec = importlib.util.spec_from_file_location("print_widgets", Path(__file__).with_name("native-print-driver.py"))
widgets = importlib.util.module_from_spec(widgets_spec)
widgets_spec.loader.exec_module(widgets)


class PrintPixelsTest(unittest.TestCase):
    def word(self, text, x, y, width=40):
        return {"text": text, "left": x, "top": y, "width": width, "height": 14}

    def fixture(self):
        words = [self.word("Cancel", 100, 100), self.word("Print", 320, 100),
                 self.word("General", 100, 145), self.word("Printer", 120, 180)]
        return words, [self.word("Print", 600, 100)], [self.word("AtomQualification", 150, 220, 120)], (590, 92, 670, 122), (100, 212, 670, 240)

    def test_selected_queue_and_native_header_geometry_are_required(self):
        rows, accept, queue, button, selection = self.fixture()
        result = print_pixels.identify(rows, accept, queue, button, selection, widgets)
        self.assertEqual(result["queue"]["selection_region"], selection)
        self.assertEqual(result["print"]["control_region"], button)
        self.assertEqual(set(result), {"cancel", "print", "queue", "title", "general", "printer"})
        self.assertEqual(print_pixels.identify(rows + accept, accept, queue, button, selection, widgets)["title"]["left"], 320)
        for missing in range(4):
            with self.assertRaises(RuntimeError): print_pixels.identify(rows[:missing] + rows[missing+1:], accept, queue, button, selection, widgets)

    def test_unselected_wrong_ambiguous_or_outside_labels_are_rejected(self):
        rows, accept, queue, button, selection = self.fixture()
        for wrong_queue in [[], queue + queue, [self.word("OtherQueue", 150, 220)], [self.word("AtomQualification2", 150, 220)], [self.word("AtomQualification", 10, 220, 120)]]:
            with self.assertRaises(RuntimeError): print_pixels.identify(rows, accept, wrong_queue, button, selection, widgets)
        with self.assertRaises(RuntimeError): print_pixels.identify(rows + [rows[0]], accept, queue, button, selection, widgets)
        with self.assertRaises(RuntimeError): print_pixels.identify(rows, [self.word("Print", 600, 160)], queue, button, selection, widgets)
        wrong_order = [*rows[:3], self.word("Printer", 120, 130)]
        with self.assertRaises(RuntimeError): print_pixels.identify(wrong_order, accept, queue, button, selection, widgets)

    def test_band_comes_from_observed_unique_header_and_selected_row(self):
        rows, _accept, _queue, button, selection = self.fixture()
        self.assertEqual(print_pixels.native_band(rows, [button], [selection], (1600, 1200), widgets), ((75, 80, 682, 256), button, selection))
        for buttons, selections in [([button, button], [selection]), ([button], [selection, selection]), ([], [selection]), ([button], [(100, 800, 670, 824)])]:
            with self.assertRaises(RuntimeError): print_pixels.native_band(rows, buttons, selections, (1600, 1200), widgets)
        with self.assertRaises(RuntimeError): print_pixels.native_band(rows + [rows[0]], [button], [selection], (1600, 1200), widgets)

    def test_color_regions_distinguish_selected_row_from_small_controls(self):
        class Image:
            size = (360, 80)
            def getdata(self):
                return [(10, 160, 20) if 10 <= x < 90 and 10 <= y < 44 else
                        (233, 84, 32) if 110 <= x < 350 and 10 <= y < 34 else (255, 255, 255)
                        for y in range(80) for x in range(360)]
        self.assertEqual(print_pixels.colored_regions(Image(), "accept"), [(10, 10, 90, 44)])
        self.assertEqual(print_pixels.colored_regions(Image(), "selection"), [(110, 10, 350, 34)])
        with self.assertRaises(ValueError): print_pixels.colored_regions(Image(), "unknown")

    def test_native_deadline_is_checked_before_any_ocr_process(self):
        image = SimpleNamespace(size=(1600, 1200)); image.convert = lambda _mode: image
        fake_pil = SimpleNamespace(Image=SimpleNamespace(open=lambda _file: image), ImageOps=SimpleNamespace())
        with mock.patch.dict("sys.modules", {"PIL": fake_pil}), mock.patch.object(print_pixels.subprocess, "run") as run:
            with self.assertRaisesRegex(RuntimeError, "deadline"):
                print_pixels.inspect_pixels(Path("frame.png"), Path("scratch"), 0, widgets)
        run.assert_not_called()

    def test_ocr_keeps_original_per_call_limit_and_remaining_deadline(self):
        image = SimpleNamespace(size=(1600, 1200)); image.convert = lambda _mode: image
        fake_pil = SimpleNamespace(Image=SimpleNamespace(open=lambda _file: image), ImageOps=SimpleNamespace())
        parsing = SimpleNamespace(parse_words=mock.Mock(side_effect=RuntimeError("stop after OCR")))
        for deadline, expected in [(30, 10), (8, 3)]:
            with mock.patch.dict("sys.modules", {"PIL": fake_pil}), mock.patch.object(print_pixels.time, "monotonic", return_value=5), mock.patch.object(print_pixels.subprocess, "run", return_value=SimpleNamespace(stdout="")) as run:
                with self.assertRaisesRegex(RuntimeError, "stop after OCR"):
                    print_pixels.inspect_pixels(Path("frame.png"), Path("scratch"), deadline, parsing)
            self.assertEqual(run.call_args.kwargs["timeout"], expected)


class TabletInputTest(unittest.TestCase):
    def test_header_recovers_brand_from_actual_caption_without_dropping_required_labels(self):
        tsv = "level\tleft\ttop\twidth\theight\ttext\n" + "\n".join(
            "5\t%s\t300\t%s\t14\t%s" % (left, width, text)
            for left, width, text in [(100, 45, "Cancel"), (400, 25, "Add"), (500, 55, "dataset"), (600, 30, "pack")])
        class Image:
            size = (1600, 1200); width = 1600
            def convert(self, _mode): return self
            def crop(self, _bounds): return Crop()
        class Crop:
            width = 100; height = 50
            def resize(self, _size): return self
            def save(self, _target): pass
        caption = ["Add A.T.O.M dataset pack"]
        full_frame = [tsv]
        def ocr(args, **_kwargs):
            file = Path(args[1]).name
            return SimpleNamespace(stdout=full_frame[0] if file == "owned-frame.png" else "Select" if file == "open-location-select.png" else caption[0])
        with mock.patch.dict("sys.modules", {"PIL": SimpleNamespace(Image=SimpleNamespace(open=lambda _file: Image()))}), mock.patch.object(pixels.subprocess, "run", side_effect=ocr), mock.patch.object(pixels.time, "monotonic", return_value=0), mock.patch.object(pixels, "orange_regions", return_value=[(900, 10, 980, 40)]):
            row = pixels.observe_header(Path("owned-frame.png"), "Add A.T.O.M dataset pack", 12, location.location_labels)
            self.assertTrue(all(row["labels"].values()))
            self.assertEqual(row["caption_bounds"], [394, 294, 636, 316])
            full_frame[0] += "\n5\t50\t50\t35\t14\tA.T.O.M"
            for missing in ["Add dataset pack", "Add A.T.O.M pack", "A.T.O.M dataset pack", "Add A.T.0.M dataset pack", "Add A.T.X.M dataset pack"]:
                caption[0] = missing
                row = pixels.observe_header(Path("owned-frame.png"), "Add A.T.O.M dataset pack", 12, location.location_labels)
                self.assertFalse(all(row["labels"].values()))
            caption[0] = "Add A.T.O.M dataset pack"
            full_frame[0] += "\n5\t700\t300\t30\t14\tAdd"
            row = pixels.observe_header(Path("owned-frame.png"), "Add A.T.O.M dataset pack", 12, location.location_labels)
            self.assertFalse(all(row["labels"].values()))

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
        calls, qmp = self.fixture()
        labels = {label: True for label in location.location_labels("", "Open A.T.O.M project")}
        localized = {"mode": 11, "labels": labels, "caption_mode": 7, "caption_bounds": [300, 100, 500, 130], "select_bounds": [600, 100, 680, 134]}
        receipt = location.wait_for_location(qmp, lambda _number: Path("frame.png"), "Open A.T.O.M project", localizer=lambda *_args: localized)
        self.assertEqual(receipt["observation"]["caption_mode"], 7)
        self.assertEqual(receipt["observation"]["caption_bounds"], localized["caption_bounds"])
        self.assertEqual(len(calls), 1)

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
