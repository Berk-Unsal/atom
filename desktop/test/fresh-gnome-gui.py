#!/usr/bin/env python3
"""Operate GNOME Software only inside the explicitly owned qualification VM."""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import time


def command(*args):
    return subprocess.run(args, text=True, capture_output=True, timeout=30)


def default_launch(widgets, api, context):
    """Use the installed desktop entry with no inspection/automation flags."""
    from gi.repository import Gio
    entry = Gio.DesktopAppInfo.new("io.github.berk-unsal.atom.desktop")
    assert entry is not None and entry.get_executable() == "/opt/atom-planner/atom-desktop"
    assert entry.launch([], None), "Normal installed desktop launcher refused launch"
    application = None
    deadline = time.monotonic() + 120
    while time.monotonic() < deadline:
        while context.pending():
            context.iteration(False)
        for candidate in list(api.Registry.getDesktop(0)):
            try:
                process = Path(f"/proc/{candidate.get_process_id()}")
                if (process.stat().st_uid == os.getuid() and
                        (process / "exe").resolve(strict=True) == Path("/opt/atom-planner/atom-desktop")):
                    candidate.clear_cache()
                    buttons = list(widgets.matching(candidate, lambda node:
                        node.name == "Run Sector" and node.getRole() == api.ROLE_PUSH_BUTTON and widgets.ready(node, api)))
                    if len(buttons) == 1:
                        application = candidate
                        break
            except (FileNotFoundError, ProcessLookupError, *widgets.READ_ERRORS):
                continue
        if application is not None:
            break
        time.sleep(0.25)
    assert application is not None, "Default launch did not expose a real visible plannable workspace"
    pid = application.get_process_id()
    rows = []
    for line in command("ps", "-ax", "-o", "pid=,ppid=,comm=").stdout.splitlines():
        values = line.split(None, 2)
        if len(values) == 3:
            rows.append({"pid": int(values[0]), "parent_pid": int(values[1]), "executable": Path(values[2]).name})
    owned = {pid}
    while True:
        expanded = owned | {row["pid"] for row in rows if row["parent_pid"] in owned}
        if expanded == owned:
            break
        owned = expanded
    tree = [row for row in rows if row["pid"] in owned]
    assert len([row for row in tree if row["executable"] == "atom-api"]) == 1
    profile = Path.home() / ".local/share/atom/webview"
    assert profile.is_dir() and profile.stat().st_uid == os.getuid()
    assert command("findmnt", "-n", "-o", "FSTYPE", "--target", str(profile)).stdout.strip() == "ext4"
    files = list(widgets.matching(application, lambda node: node.name == "File" and widgets.ready(node, api)))
    assert len(files) == 1 and widgets.activate(files[0]), "Native File menu could not be opened"
    deadline = time.monotonic() + 15
    quit_invoked = False
    while time.monotonic() < deadline:
        while context.pending():
            context.iteration(False)
        application.clear_cache()
        buttons = list(widgets.matching(application, lambda node:
            node.name == "Quit" and node.getRole() == api.ROLE_MENU_ITEM and widgets.ready(node, api)))
        if len(buttons) == 1:
            quit_invoked = True
            assert widgets.activate(buttons[0]), "Ordinary native Quit refused activation"
            break
        time.sleep(0.1)
    assert quit_invoked, "Native Quit menu item was not available"
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        if all(not Path(f"/proc/{child}").exists() for child in owned):
            return {"result": "PASS", "desktop_entry": entry.get_id(), "inspection_flags": False,
                    "visible_enabled_run_sector": True, "normal_profile_fs": "ext4",
                    "processes": tree, "native_menu_quit_and_owned_exit": True}
        time.sleep(0.05)
    raise RuntimeError("Default-launch owned processes survived ordinary Quit")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate", required=True)
    parser.add_argument("--nonce", required=True)
    parser.add_argument("--version", required=True)
    parser.add_argument("--default-launch", action="store_true")
    args = parser.parse_args()
    password = sys.stdin.readline().strip()
    marker = Path("/etc/atom-fresh-gnome-ci.json")
    assert marker.is_file() and not marker.is_symlink() and marker.stat().st_uid == 0
    identity = json.loads(marker.read_text())
    assert identity == {"uid": os.getuid(), "user": "atom-ci", "nonce": args.nonce}
    assert os.getuid() >= 1001 and Path.home() == Path("/home/atom-ci")
    candidate = Path(args.candidate).resolve(strict=True)
    share = candidate.parent.parent
    assert candidate.suffix == ".deb" and candidate.parent.name == "installer"
    assert share.name == "share" and share.parent.name.startswith("atom-fresh-gnome-")
    assert share.stat().st_uid == os.getuid() and share.stat().st_mode & 0o777 == 0o700
    assert command("findmnt", "-n", "-o", "FSTYPE", "--target", str(share)).stdout.strip() == "9p"
    assert command("dpkg-query", "-W", "-f=${Status}", "atom-planner").stdout.strip() != "install ok installed"
    assert "--local-filename" in command("gnome-software", "--help").stdout
    assert "libgtk-4.so" in command("ldd", "/usr/bin/gnome-software").stdout, "Expected the qualified GTK4 Software manager"
    assert password and len(password) == 32

    import pyatspi
    from gi.repository import GLib
    spec = importlib.util.spec_from_file_location("native_widgets", candidate.parent / "native-dialog-driver.py")
    widgets = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(widgets)
    widgets.READ_ERRORS = (*widgets.READ_ERRORS, GLib.Error)
    result = {"result": "FAIL", "scope": "Actual GNOME Software local-file installation only; not D11 or distribution approval",
              "install_button_activations": 0, "authentication_submissions": 0,
              "native_widgets_only": True, "terminal_package_install": False, "button_state_observations": [], "ready_install_counts": [],
              "software_gtk4_verified": True, "release_offer_postponements": 0}
    log = (Path.home() / ".cache/atom-qualification-software.log").open("w")
    launcher = None
    last_tree = []
    try:
        launcher = subprocess.Popen(["gnome-software", "--local-filename=" + str(candidate)],
                                    stdin=subprocess.DEVNULL, stdout=log, stderr=log)
        context = GLib.MainContext.default()
        deadline = time.monotonic() + 480
        password_entered = False
        while time.monotonic() < deadline:
            while context.pending():
                context.iteration(False)
            installed = command("dpkg-query", "-W", "-f=${Status}\t${Version}", "atom-planner")
            if installed.returncode == 0 and installed.stdout.strip() == "install ok installed\t" + args.version:
                assert result["install_button_activations"] == 1
                executable = Path("/opt/atom-planner/atom-desktop")
                assert executable.is_file() and executable.stat().st_uid == 0
                assert not Path("/opt/atom-planner/chrome-sandbox").exists()
                tools = command("sh", "-c", 'for tool in node npm go git docker cc gcc; do command -v "$tool" && true; done; true').stdout.splitlines()
                assert not tools, "Developer tools appeared during GUI install"
                assert command("dpkg", "--audit").stdout.strip() == ""
                result.update(result="GRAPHICAL_INSTALL_PASS", installed_version=args.version,
                              root_owned_executable=True, developer_tools_found=tools,
                              dependency_audit_empty=True)
                if args.default_launch:
                    result["default_launch"] = default_launch(widgets, pyatspi, context)
                break
            observed = []
            for application in list(pyatspi.Registry.getDesktop(0)):
                try:
                    pid = application.get_process_id()
                    process = Path(f"/proc/{pid}")
                    if process.stat().st_uid != os.getuid():
                        continue
                    executable = str((process / "exe").resolve(strict=True))
                    release_checker = Path("/usr/lib/ubuntu-release-upgrader/check-new-release-gtk")
                    arguments = (process / "cmdline").read_bytes().split(b"\0")
                    if (str(release_checker).encode() in arguments and release_checker.is_file()
                            and release_checker.stat().st_uid == 0 and (process / "exe").stat().st_uid == 0):
                        # Keep this explicitly targeted 24.04 guest on its
                        # supported OS through the real visible postponement.
                        application.clear_cache()
                        offers = list(widgets.matching(application, lambda node:
                            node.getRole() in (pyatspi.ROLE_FRAME, pyatspi.ROLE_DIALOG) and
                            node.name.startswith("Ubuntu ") and node.name.endswith(" LTS Upgrade Available")
                            and widgets.ready(node, pyatspi)))
                        for offer in offers:
                            later = list(widgets.matching(offer, lambda node:
                                node.getRole() == pyatspi.ROLE_PUSH_BUTTON and
                                node.name.replace("_", "").strip() == "Ask Me Later" and widgets.ready(node, pyatspi)))
                            if len(later) == 1 and not result["release_offer_postponements"]:
                                result["release_offer_postponements"] = 1
                                assert widgets.activate(later[0]), "OS release offer refused postponement"
                        continue
                    if executable not in ["/usr/bin/gnome-software", "/usr/bin/gnome-shell",
                                          "/usr/lib/policykit-1-gnome/polkit-gnome-authentication-agent-1"]:
                        continue
                    application.clear_cache()
                    # Snapshot labels/roles only; never editable values or a
                    # post-authentication tree containing fixture credentials.
                    if not password_entered:
                        tree = widgets.snapshot(application)
                        observed.extend(tree[:20] + tree[-100:])
                    if executable == "/usr/bin/gnome-software" and not result["install_button_activations"]:
                        for node in widgets.matching(application, lambda node: node.name.replace("_", "").strip().casefold() == "install" and node.getRole() == pyatspi.ROLE_PUSH_BUTTON):
                            state = node.getState()
                            flags = {name: state.contains(getattr(pyatspi, "STATE_" + name.upper())) for name in ["showing", "visible", "enabled", "sensitive"]}
                            if flags not in result["button_state_observations"]:
                                result["button_state_observations"].append(flags)
                        buttons = list(widgets.matching(application, lambda node:
                            node.getRole() == pyatspi.ROLE_PUSH_BUTTON and
                            node.name.replace("_", "").strip().casefold() == "install" and widgets.gtk4_ready(node, pyatspi)))
                        if len(buttons) not in result["ready_install_counts"]:
                            result["ready_install_counts"].append(len(buttons))
                        if len(buttons) == 1 and any(row["name"].startswith("A.T.O.M") for row in widgets.snapshot(application)):
                            # Set before action: destruction of the widget must
                            # never cause a second installation request.
                            result["install_button_activations"] = 1
                            assert widgets.activate(buttons[0]), "Install button refused its action"
                    elif executable != "/usr/bin/gnome-software" and result["install_button_activations"]:
                        entries = list(widgets.matching(application, lambda node:
                            node.getRole() == pyatspi.ROLE_PASSWORD_TEXT and widgets.ready(node, pyatspi)))
                        buttons = list(widgets.matching(application, lambda node:
                            node.getRole() == pyatspi.ROLE_PUSH_BUTTON and
                            node.name.replace("_", "").strip().casefold() == "authenticate" and widgets.ready(node, pyatspi)))
                        if len(entries) == 1 and len(buttons) == 1 and not result["authentication_submissions"]:
                            assert entries[0].queryEditableText().setTextContents(password)
                            password_entered = True
                            last_tree = []
                            result["authentication_submissions"] = 1
                            assert widgets.activate(buttons[0]), "Authentication button refused its action"
                except (FileNotFoundError, ProcessLookupError, *widgets.READ_ERRORS):
                    # A read-only observation may race a destroyed widget.
                    # Action counters survive and prohibit blind replay.
                    continue
            if observed and not password_entered:
                last_tree = observed[-120:]
            time.sleep(0.5)
        else:
            raise RuntimeError("GNOME Software did not complete a single graphical installation within 480 seconds")
    except Exception as error:
        result["result"] = "FAIL"
        result["failure"] = str(error).replace(password, "[redacted]")
        result["pre_auth_widget_labels"] = last_tree
    finally:
        # No raw package-manager log, desktop password, or arbitrary guest
        # filesystem content leaves this disposable guest.
        log.close()
    print(json.dumps(result))
    return 0 if result["result"] == "GRAPHICAL_INSTALL_PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
