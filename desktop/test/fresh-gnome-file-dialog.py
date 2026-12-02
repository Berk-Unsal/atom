#!/usr/bin/env python3
"""Drive only a root-marked fresh guest's actual owned GTK/GNOME portal."""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import time


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pid", type=int)
    parser.add_argument("--title", required=True)
    parser.add_argument("--action", choices=["save", "open", "cancel"], required=True)
    parser.add_argument("--target", required=True)
    parser.add_argument("--root", required=True)
    parser.add_argument("--nonce", required=True)
    args = parser.parse_args()
    marker = Path("/etc/atom-fresh-gnome-ci.json")
    assert marker.is_file() and not marker.is_symlink() and marker.stat().st_uid == 0
    assert json.loads(marker.read_text()) == {"uid": os.getuid(), "user": "atom-ci", "nonce": args.nonce}
    assert os.getuid() >= 1001
    root = Path(args.root).resolve(strict=True)
    share = root.parent
    assert root.name == "native-surfaces" and share.name == "share" and share.parent.name.startswith("atom-fresh-gnome-")
    for directory in [root, share]:
        assert directory.stat().st_uid == os.getuid() and directory.stat().st_mode & 0o777 == 0o700
    assert subprocess.check_output(["findmnt", "-n", "-o", "FSTYPE", "--target", str(root)], text=True).strip() == "9p"
    target = Path(args.target)
    assert target.is_absolute() and target.parent.resolve(strict=True).is_relative_to(root)
    assert args.title in ["Save A.T.O.M project", "Open A.T.O.M project", "Export project copy", "Save A.T.O.M report", "Add A.T.O.M dataset pack"]
    def owned_portal(pid):
        process = Path(f"/proc/{pid}")
        executable = (process / "exe").resolve(strict=True)
        if (process.stat().st_uid == os.getuid() and executable.stat().st_uid == 0 and
                executable.name in ["xdg-desktop-portal-gnome", "xdg-desktop-portal-gtk"]):
            return executable
        return None
    if args.pid:
        assert owned_portal(args.pid) is not None

    import pyatspi
    from gi.repository import GLib
    spec = importlib.util.spec_from_file_location("native_widgets", Path(__file__).with_name("native-dialog-driver.py"))
    widgets = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(widgets)
    widgets.READ_ERRORS = (*widgets.READ_ERRORS, GLib.Error)
    context = GLib.MainContext.default()
    deadline = time.monotonic() + 25
    selected = args.action == "cancel"
    visited = set()
    last_tree = []
    toolkits = {}
    while time.monotonic() < deadline:
        while context.pending():
            context.iteration(False)
        dialog = None
        for application in list(pyatspi.Registry.getDesktop(0)):
            try:
                pid = application.get_process_id()
                if args.pid and pid != args.pid:
                    continue
                executable = owned_portal(pid)
                if executable is None:
                    continue
                if executable not in toolkits:
                    libraries = subprocess.check_output(["ldd", str(executable)], text=True, timeout=10)
                    if "libgtk-4.so" in libraries:
                        toolkits[executable] = "gtk4"
                    elif "libgtk-3.so" in libraries:
                        toolkits[executable] = "gtk3"
                    else:
                        raise RuntimeError("Owned portal does not expose a qualified GTK library")
                toolkit = toolkits[executable]
                is_ready = widgets.gtk4_ready if toolkit == "gtk4" else widgets.ready
                dialog = widgets.find_dialog([application], pid, args.title, pyatspi, is_ready=is_ready)
                if dialog is not None:
                    break
            except (FileNotFoundError, ProcessLookupError, *widgets.READ_ERRORS):
                continue
        if dialog is not None:
            last_tree = widgets.snapshot(dialog)
            if not selected:
                selected = (widgets.set_save_path(dialog, target, pyatspi, is_ready=is_ready) if args.action == "save"
                            else widgets.select_open_path(dialog, target, pyatspi, visited, is_ready=is_ready))
                time.sleep(0.2)
                continue
            button = widgets.accept(dialog, args.action, pyatspi, is_ready=is_ready)
            if button:
                print(json.dumps({"pid": pid, "portal": executable.name, "toolkit": toolkit, "title": args.title,
                                  "operation": args.action, "button": button, "target": str(target),
                                  "native_widgets_only": True, "tree": last_tree[-80:]}, ensure_ascii=False))
                return
        time.sleep(0.2)
    raise RuntimeError("Owned fresh-GNOME file chooser did not complete: " + json.dumps(last_tree[-80:], ensure_ascii=False))


if __name__ == "__main__":
    main()
