#!/usr/bin/env python3
"""Operate the owned VM's observed native Print dialog exactly once."""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import platform
import stat
import subprocess
import sys
import time
from types import SimpleNamespace


def module(name, filename):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(filename))
    loaded = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(loaded)
    return loaded


def tablet_click(qmp, point, size=(1600, 1200)):
    assert len(point) == 2 and all(0 <= value < bound for value, bound in zip(point, size))
    mice = qmp("query-mice")
    assert len([mouse for mouse in mice if mouse["current"] and mouse["absolute"]]) == 1
    events = [{"type": "abs", "data": {"axis": axis, "value": round(value * 32767 / (bound - 1))}}
              for axis, value, bound in zip(["x", "y"], point, size)]
    qmp("input-send-event", {"events": events + [{"type": "btn", "data": {"button": "left", "down": True}}]})
    qmp("input-send-event", {"events": [{"type": "btn", "data": {"button": "left", "down": False}}]})


def owned_display(control):
    if (os.environ.get("GITHUB_ACTIONS") != "true" or os.environ.get("RUNNER_ENVIRONMENT") != "github-hosted"
            or sys.platform != "linux" or platform.machine() != "x86_64" or os.getuid() < 1001):
        raise SystemExit("Fresh GNOME Print input requires the owned disposable hosted Ubuntu VM")
    control = Path(control)
    assert control.is_absolute() and control.resolve(strict=True) == control
    transport, workspace = control.parent, control.parent.parent
    assert transport.name == "transport" and workspace.name.startswith("atom-fresh-gnome-")
    assert workspace.parent == Path(os.environ["RUNNER_TEMP"]).resolve(strict=True)
    for target, mode in [(control, 0o600), (transport, 0o700), (workspace, 0o700)]:
        metadata = target.lstat()
        assert not target.is_symlink() and metadata.st_uid == os.getuid() and metadata.st_mode & 0o777 == mode
    configuration = json.loads(control.read_text())
    assert configuration["uid"] == os.getuid() and configuration["user"] == "atom-ci"
    monitor = transport / "qmp.sock"
    assert stat.S_ISSOCK(monitor.lstat().st_mode) and monitor.stat().st_uid == os.getuid()
    vm = module("owned_fresh_vm", "fresh-gnome-vm.py")
    owner = SimpleNamespace(monitor=monitor)
    qmp = lambda execute, arguments=None: vm.Guest.qmp(owner, execute, arguments)
    assert qmp("query-name") == {"name": "atom-fresh-gnome-owned"}
    return transport, qmp


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--control", required=True)
    parser.add_argument("--action", choices=["cancel", "print"], default="cancel")
    args = parser.parse_args()
    transport, qmp = owned_display(args.control)
    widgets = module("print_pixel_labels", "native-print-driver.py")
    from PIL import Image
    output = Path(__file__).resolve().parents[1] / f"test-results/fresh-gnome-print-{args.action}-dialog.png"
    deadline = time.monotonic() + 35
    labels = None
    while time.monotonic() < deadline:
        frame = transport / "print-dialog.ppm"
        qmp("screendump", {"filename": str(frame)})
        image = Image.open(frame)
        assert image.size == (1600, 1200), "Unexpected owned guest display geometry"
        image.save(output)
        if args.action == "print":
            try:
                selected = widgets.inspect_pixels(output, transport, expected_size=(1600, 1200))
                labels = {"selected_local_queue": "AtomQualification", "widgets": selected}
                break
            except RuntimeError:
                time.sleep(0.2)
                continue
        observed = subprocess.run(["tesseract", str(output), "stdout", "--psm", "11", "tsv"],
                                  capture_output=True, text=True, timeout=10, check=True)
        words = widgets.parse_words(observed.stdout)
        counts = {label: len([word for word in words if widgets.normalized(word["text"]) == label])
                  for label in ["print", "cancel", "general", "printer"]}
        if counts["print"] >= 2 and counts["cancel"] == 1 and counts["general"] and counts["printer"]:
            cancel = next(word for word in words if widgets.normalized(word["text"]) == "cancel")
            cancel_x, cancel_y = widgets.center(cancel)
            print_words = [word for word in words if widgets.normalized(word["text"]) == "print"]
            accepts = [word for word in print_words if widgets.center(word)[0] > cancel_x + 50
                       and abs(widgets.center(word)[1] - cancel_y) <= max(12, cancel["height"])]
            general = [word for word in words if widgets.normalized(word["text"]) == "general"]
            printer = [word for word in words if widgets.normalized(word["text"]) == "printer"]
            if (accepts and any(tab["top"] < header["top"] for tab in general for header in printer)
                    and any(title["top"] < min(tab["top"] for tab in general) for title in print_words)):
                labels = counts
                break
        time.sleep(0.2)
    assert labels is not None, "The actual native Print title, Cancel, General tab and Printer table were not identified"
    # No blind input/replay: the actual virtual display was observed first.
    if args.action == "cancel":
        qmp("send-key", {"keys": [{"type": "qcode", "data": "esc"}], "hold-time": 100})
    else:
        tablet_click(qmp, widgets.center(selected["print"]))
    print(json.dumps({"scope": "Owned fresh VM actual native Print action only; completed output and full D11 acceptance require separate caller checks",
                      "action": args.action,
                      "display_pixels": {"width": 1600, "height": 1200}, "native_control_labels": labels,
                      "native_widgets_only": True, "input": "one QEMU USB keyboard Escape" if args.action == "cancel" else "one QEMU USB tablet click on observed native Print",
                      "input_requests": 1}))


if __name__ == "__main__":
    main()
