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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate", required=True)
    parser.add_argument("--nonce", required=True)
    parser.add_argument("--version", required=True)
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
    assert password and len(password) == 32

    import pyatspi
    from gi.repository import GLib
    spec = importlib.util.spec_from_file_location("native_widgets", candidate.parent / "native-dialog-driver.py")
    widgets = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(widgets)
    widgets.READ_ERRORS = (*widgets.READ_ERRORS, GLib.Error)
    result = {"result": "FAIL", "scope": "Actual GNOME Software local-file installation only; not D11 or distribution approval",
              "install_button_activations": 0, "authentication_submissions": 0,
              "native_widgets_only": True, "terminal_package_install": False}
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
                break
            observed = []
            for application in list(pyatspi.Registry.getDesktop(0)):
                try:
                    pid = application.get_process_id()
                    process = Path(f"/proc/{pid}")
                    if process.stat().st_uid != os.getuid():
                        continue
                    executable = str((process / "exe").resolve(strict=True))
                    if executable not in ["/usr/bin/gnome-software", "/usr/bin/gnome-shell",
                                          "/usr/lib/policykit-1-gnome/polkit-gnome-authentication-agent-1"]:
                        continue
                    application.clear_cache()
                    # Snapshot labels/roles only; never editable values or a
                    # post-authentication tree containing fixture credentials.
                    if not password_entered:
                        observed.extend(widgets.snapshot(application)[-100:])
                    if executable == "/usr/bin/gnome-software" and not result["install_button_activations"]:
                        buttons = list(widgets.matching(application, lambda node:
                            node.getRole() == pyatspi.ROLE_PUSH_BUTTON and
                            node.name.replace("_", "").strip().casefold() == "install" and widgets.ready(node, pyatspi)))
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
