#!/usr/bin/env python3
"""Expose the real Location entry in an observed owned-VM file chooser."""
import argparse
import importlib.util
import json
from pathlib import Path
import subprocess
import time


class LocationLabelsMissing(RuntimeError):
    pass


def observe_location_text(png, mode=3, timeout=3):
    # Automatic layout retains GNOME's orange Select button in the observed
    # X11 frame; sparse mode 11 drops it even though the dialog is complete.
    return subprocess.run(["tesseract", str(png), "stdout", "--psm", str(mode)],
                          capture_output=True, text=True, timeout=timeout, check=True).stdout


def location_labels(observed, title):
    required = {"cancel", "select", "atom"}
    titles = {"Open A.T.O.M project": {"open", "project"},
              "Add A.T.O.M dataset pack": {"add", "dataset", "pack"}}
    assert title in titles
    required |= titles[title]
    words = {"".join(char for char in word.casefold() if char.isalpha()) for word in observed.split()}
    return {label: label in words for label in sorted(required)}


def send_location_shortcut(qmp, observed, title):
    return send_checked_location(qmp, location_labels(observed, title), title)


def send_checked_location(qmp, labels, title):
    assert set(labels) == set(location_labels("", title)) and all(value is True for value in labels.values()), "Actual native chooser title and action labels were not identified"
    qmp("send-key", {"keys": [{"type": "qcode", "data": "ctrl"}, {"type": "qcode", "data": "l"}], "hold-time": 100})
    return {"kind": "native-location", "input_requests": 1, "input_sent": True}


def observe_and_send_location(qmp, png, title, observations=None, deadline=None, localizer=None):
    observations = [] if observations is None else observations
    if localizer is not None:
        localized = localizer(png, title, deadline, location_labels)
        observations.append(localized)
        labels = localized.get("labels", {})
        if labels and all(labels.values()) and time.monotonic() < deadline:
            return send_checked_location(qmp, labels, title)
    for mode in [3, 11, 12]:
        if deadline is not None and time.monotonic() >= deadline:
            break
        try:
            text = (observe_location_text(png, mode) if deadline is None else
                    observe_location_text(png, mode, timeout=max(0.01, min(3, deadline - time.monotonic()))))
        except (subprocess.TimeoutExpired, subprocess.CalledProcessError) as error:
            observations.append({"mode": mode, "ocr_error": type(error).__name__})
            continue
        labels = location_labels(text, title)
        observations.append({"mode": mode, "labels": labels})
        if all(labels.values()):
            if deadline is not None and time.monotonic() >= deadline:
                break
            return send_location_shortcut(qmp, text, title)
    raise LocationLabelsMissing("Native Location label observations: " + json.dumps(observations))


def wait_for_location(qmp, capture, title, localizer=None):
    deadline = time.monotonic() + 12
    frames = 0
    last_observations = []
    while time.monotonic() < deadline:
        frames += 1
        last_observations = []
        try:
            receipt = observe_and_send_location(qmp, capture(frames), title, last_observations, deadline, localizer)
            return {**receipt, "observation": {"frames": frames, "layout": last_observations[-1]["mode"],
                                                "labels": last_observations[-1]["labels"],
                                                **({"caption_bounds": last_observations[-1]["caption_bounds"], "caption_mode": last_observations[-1]["caption_mode"]} if "caption_bounds" in last_observations[-1] else {}),
                                                **({"select_bounds": last_observations[-1]["select_bounds"]} if "select_bounds" in last_observations[-1] else {})}}
        except LocationLabelsMissing:
            # Read-only paint/recognition observations are repeatable; QMP
            # input failures are deliberately not caught or replayed here.
            time.sleep(0.1)
    raise RuntimeError("Native Location label observations: " + json.dumps({"frames": frames, "last": last_observations, "input_requests": 0}))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--control", required=True)
    parser.add_argument("--title", required=True)
    args = parser.parse_args()
    spec = importlib.util.spec_from_file_location("owned_native_display", Path(__file__).with_name("fresh-gnome-print-cancel.py"))
    display = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(display)
    stage = "owned display"
    try:
        transport, qmp = display.owned_display(args.control)
    except Exception as error:
        raise RuntimeError("Native Location guard: " + json.dumps({"stage": stage, "failure_type": type(error).__name__, "input_requests": 0})) from None
    def capture(number):
        try:
            frame = transport / "open-location.ppm"
            qmp("screendump", {"filename": str(frame)})
            from PIL import Image
            image = Image.open(frame)
            assert image.size == (1600, 1200)
            output = Path(__file__).resolve().parents[1] / "test-results"
            if number == 1:
                image.save(output / "fresh-gnome-location-first-frame.png")
            image.save(output / "fresh-gnome-location-last-frame.png")
            png = transport / "open-location.png"
            image.save(png)
            return png
        except Exception as error:
            raise RuntimeError("Native Location guard: " + json.dumps({"stage": "native frame", "failure_type": type(error).__name__, "input_requests": 0})) from None
    pixels = display.module("owned_native_location_pixels", "fresh-gnome-location-pixels.py")
    print(json.dumps(wait_for_location(qmp, capture, args.title, localizer=pixels.observe_header)))


if __name__ == "__main__":
    main()
