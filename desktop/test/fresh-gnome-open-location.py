#!/usr/bin/env python3
"""Expose the real Location entry in an observed owned-VM file chooser."""
import argparse
import importlib.util
import json
from pathlib import Path
import subprocess


def observe_location_text(png):
    # Automatic layout retains GNOME's orange Select button in the observed
    # X11 frame; sparse mode 11 drops it even though the dialog is complete.
    return subprocess.run(["tesseract", str(png), "stdout", "--psm", "3"],
                          capture_output=True, text=True, timeout=10, check=True).stdout


def send_location_shortcut(qmp, observed, title):
    required = {"cancel", "select", "atom"}
    titles = {"Open A.T.O.M project": {"open", "project"},
              "Add A.T.O.M dataset pack": {"add", "dataset", "pack"}}
    assert title in titles
    required |= titles[title]
    words = {"".join(char for char in word.casefold() if char.isalpha()) for word in observed.split()}
    assert required <= words, "Actual native chooser title and action labels were not identified"
    qmp("send-key", {"keys": [{"type": "qcode", "data": "ctrl"}, {"type": "qcode", "data": "l"}], "hold-time": 100})
    return {"kind": "native-location", "input_requests": 1, "input_sent": True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--control", required=True)
    parser.add_argument("--title", required=True)
    args = parser.parse_args()
    spec = importlib.util.spec_from_file_location("owned_native_display", Path(__file__).with_name("fresh-gnome-print-cancel.py"))
    display = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(display)
    transport, qmp = display.owned_display(args.control)
    frame = transport / "open-location.ppm"
    qmp("screendump", {"filename": str(frame)})
    from PIL import Image
    image = Image.open(frame)
    assert image.size == (1600, 1200), "Unexpected owned guest display geometry"
    png = transport / "open-location.png"
    image.save(png)
    print(json.dumps(send_location_shortcut(qmp, observe_location_text(png), args.title)))


if __name__ == "__main__":
    main()
