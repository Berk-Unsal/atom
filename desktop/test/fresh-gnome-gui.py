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


class AuthenticationActionError(Exception):
    """A requested authentication action must fail instead of being replayed."""


class PackageOpenActionError(Exception):
    """Opening the package is an action, never a replayable tree read."""


def advance_package_open(application, widgets, api, evidence, open_package):
    if evidence.get("package_open_requests"):
        return True
    frames = list(widgets.matching(application, lambda node: node.getRole() == api.ROLE_FRAME
                                  and node.name == "Software" and widgets.gtk4_ready(node, api), limit=8192))
    overviews = list(widgets.matching(application, lambda node: node.getRole() == api.ROLE_PANEL
                                     and node.name.replace("_", "").strip() == "Explore"
                                     and widgets.gtk4_ready(node, api), limit=8192))
    observation = {"ready_software_frames": len(frames), "ready_explore_panels": len(overviews)}
    observed = evidence.setdefault("software_warmup_observations", [])
    if observation not in observed and len(observed) < 8:
        observed.append(observation)
    if len(frames) != 1 or len(overviews) != 1:
        return False
    evidence["package_open_requests"] = 1
    try:
        open_package()
    except Exception as error:
        raise PackageOpenActionError("Opening the local package failed") from error
    return True


def authentication_action(operation, description):
    try:
        return operation()
    except Exception as error:
        raise AuthenticationActionError(description) from error


def software_install_controls(application, widgets, api):
    return list(widgets.matching(application, lambda node:
        node.name.replace("_", "").strip().casefold() == "install" and node.getRole() == api.ROLE_PUSH_BUTTON, limit=8192))


def software_log_observation(file, exit_code):
    with Path(file).open("rb") as stream:
        stream.seek(0, os.SEEK_END)
        size = stream.tell()
        stream.seek(max(0, size - 16384))
        text = stream.read(16384).decode(errors="replace").casefold()
    return {"launcher_exit_code": exit_code, "log_bytes": size,
            "flags": {"missing_file": any(label in text for label in ["no such file or directory", "file does not exist"]),
                      "unsupported_file": "unsupported" in text or "not supported" in text,
                      "packagekit_mentioned": "packagekit" in text, "error_mentioned": "error" in text or "failed" in text,
                      "bus_failure": "could not connect" in text and ("bus" in text or "dbus" in text),
                      "permission_denied": "permission denied" in text}}


def advance_authentication(application, widgets, api, password, evidence, submit_focused=None):
    # The real submit control is disabled while the native password entry is
    # empty. Fill that entry once, then observe submit becoming actionable.
    # The full shell includes its hidden overview/calendar scene before the
    # modal group; the small file-chooser budget can stop before the prompt.
    # Expand only this known-owned authentication observation, never actions.
    tree_limit = 8192
    candidates = list(widgets.matching(application, lambda node: node.getRole() == api.ROLE_PASSWORD_TEXT, limit=tree_limit))
    if not evidence["password_entry_write_requests"]:
        summary = {"tree_limit": tree_limit, "nodes_observed": len(widgets.snapshot(application, limit=tree_limit)), "password_entries": len(candidates),
                   "password_states": [{name: node.getState().contains(getattr(api, "STATE_" + name.upper()))
                                        for name in ["showing", "enabled", "sensitive"]} for node in candidates[:4]]}
        summaries = evidence.setdefault("pre_write_auth_summaries", [])
        if summary not in summaries and len(summaries) < 8:
            summaries.append(summary)
    entries = [node for node in candidates if widgets.ready(node, api)]
    if len(entries) not in evidence["ready_password_entry_counts"]:
        evidence["ready_password_entry_counts"].append(len(entries))
    if len(entries) == 1 and not evidence["password_entry_write_requests"]:
        evidence["password_entry_write_requests"] = 1
        if not authentication_action(lambda: entries[0].queryEditableText().setTextContents(password), "Native password write failed"):
            raise AuthenticationActionError("Native authentication entry refused text")
        evidence["password_entry_updated"] = True
        application.clear_cache()
    buttons = list(widgets.matching(application, lambda node:
        node.getRole() == api.ROLE_PUSH_BUTTON and
        node.name.replace("_", "").strip().casefold() == "authenticate" and widgets.ready(node, api), limit=tree_limit))
    if len(buttons) not in evidence["ready_authenticate_counts"]:
        evidence["ready_authenticate_counts"].append(len(buttons))
    if evidence["password_entry_updated"] and len(buttons) == 1 and not evidence["authentication_submissions"]:
        actions = buttons[0].queryAction()
        evidence["authentication_action_names"] = [actions.getName(index)[:32] for index in range(min(actions.nActions, 8))]
        evidence["authentication_action_preference"] = ["click", "activate", "press"]
        evidence["authentication_submissions"] = 1
        if actions.nActions == 0:
            if submit_focused is None or len(entries) != 1:
                raise AuthenticationActionError("Native authentication requires the owned keyboard adapter")
            evidence["password_focus_requests"] = 1
            if not authentication_action(lambda: entries[0].queryComponent().grabFocus(), "Native password focus failed"):
                raise AuthenticationActionError("Native password entry refused focus")
            application.clear_cache()
            if not authentication_action(lambda: entries[0].getState().contains(api.STATE_FOCUSED), "Native password focus observation failed"):
                raise AuthenticationActionError("Native password entry is not actually focused")
            evidence["authentication_submission_method"] = "one owned VM USB keyboard Enter on focused native password entry"
            authentication_action(lambda: submit_focused(application.get_process_id()), "Owned authentication keyboard submission failed")
            return
        if not authentication_action(lambda: widgets.activate(buttons[0]), "Native authentication action failed"):
            raise AuthenticationActionError("Authentication button exposes no complete action")


def launch_desktop_entry(entry, output):
    """Keep ordinary launch flags and capture only this child's private log."""
    descriptor = os.open(output, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    saved = {number: os.dup(number) for number in (1, 2)}
    try:
        for number in saved:
            os.dup2(descriptor, number)
        return entry.launch([], None)
    finally:
        for number, original in saved.items():
            os.dup2(original, number)
            os.close(original)
        os.close(descriptor)


def workspace_buttons(application, widgets, api):
    return list(widgets.matching(application, lambda node:
        node.name == "Run Sector" and node.getRole() == api.ROLE_PUSH_BUTTON, limit=8192))


def observe_accessibility_attributes(application, widgets):
    """Read extended properties as an ordinary assistive client; retain no values.

    Chromium's AtkGetAttributes enables its web-content accessibility tree.
    Merely enumerating children/roles can leave only the application/frame.
    The caller must first verify the application's actual process ownership/exe.
    """
    reads = 0
    for node in widgets.descendants(application, limit=8):
        try:
            node.getAttributes()
            reads += 1
        except widgets.READ_ERRORS:
            continue
    return reads


def open_file_menu(application, widgets, api, observations):
    controls = list(widgets.matching(application, lambda node: node.name == "File", limit=8192))
    ready = [node for node in controls if widgets.ready(node, api)]
    observations["file_menu"] = {"controls": len(controls), "ready_controls": len(ready), "candidates": []}
    for node in controls[:4]:
        action = node.queryAction()
        observations["file_menu"]["candidates"].append({
            "role": node.getRoleName(),
            "states": {flag: node.getState().contains(getattr(api, "STATE_" + flag.upper()))
                       for flag in ["showing", "enabled", "sensitive"]},
            "action_names": [action.getName(index)[:48] for index in range(min(action.nActions, 8))]})
    assert len(ready) == 1, "Native File menu is not uniquely ready"
    # Chromium MenuButtonController advertises the default action as 'open'.
    # This menu-specific vocabulary leaves ordinary chooser defaults intact.
    observations["file_menu"]["activation_requests"] = 1
    assert widgets.activate(ready[0], action_names=("open", "click", "activate", "press")), "Native File menu exposes no supported action"


def quit_menu_control(application, widgets, api, observations):
    # Chromium MenuItemView appends the displayed accelerator to its accessible
    # name. Accept only this application's exact Unix Quit command/accelerator.
    items = list(widgets.matching(application, lambda node: node.getRole() == api.ROLE_MENU_ITEM, limit=8192))
    candidates, ready, labels = [], [], []
    for node in items:
        try:
            label = node.name
            if label == "Quit" or label.startswith("Quit "):
                if len(labels) < 4:
                    labels.append(label[:96])
            if " ".join(label.split()) in ("Quit", "Quit Ctrl+Q"):
                actionable = widgets.ready(node, api)
                candidates.append(node)
                if actionable:
                    ready.append(node)
        except widgets.READ_ERRORS:
            continue
    state = {"menu_items_observed": len(items), "exact_quit_candidates": len(candidates), "ready_quit_controls": len(ready),
             "quit_labels": labels}
    states = observations.setdefault("quit_menu_observations", [])
    if state not in states and len(states) < 8:
        states.append(state)
    return ready[0] if len(ready) == 1 else None


def activate_quit_menu(button, widgets, observations):
    action = button.queryAction()
    names = [action.getName(index)[:48] for index in range(min(action.nActions, 8))]
    observations["quit_action_names"] = names
    supported = ("doDefault", "click", "activate", "press")
    verb = next((name for name in supported if name in names), None)
    assert verb is not None, "Ordinary native Quit exposes no supported action"
    observations["quit_action_requested"] = verb
    observations["quit_activation_requests"] = 1
    assert widgets.activate(button, action_names=supported), "Ordinary native Quit refused activation"


def default_launch(widgets, api, context, observations):
    """Use the installed desktop entry with no inspection/automation flags."""
    from gi.repository import Gio
    entry = Gio.DesktopAppInfo.new("io.github.berk-unsal.atom.desktop")
    assert entry is not None and entry.get_executable() == "/opt/atom-planner/atom-desktop"
    observations.update(session_type=os.environ.get("XDG_SESSION_TYPE"), display=os.environ.get("DISPLAY"),
                        wayland_display=os.environ.get("WAYLAND_DISPLAY"), xauthority_supplied=bool(os.environ.get("XAUTHORITY")),
                        accessible_app_pids=[], workspace_observations=[], accessibility_attribute_reads={})
    launch_log = Path.home() / ".cache/atom-qualification-default-launch.log"
    observations["launcher_returned"] = launch_desktop_entry(entry, launch_log)
    assert observations["launcher_returned"], "Normal installed desktop launcher refused launch"
    application = None
    deadline = time.monotonic() + 120
    while time.monotonic() < deadline:
        while context.pending():
            context.iteration(False)
        for candidate in api.Registry.getDesktop(0):
            try:
                process = Path(f"/proc/{candidate.get_process_id()}")
                if (process.stat().st_uid == os.getuid() and
                        (process / "exe").resolve(strict=True) == Path("/opt/atom-planner/atom-desktop")):
                    candidate.clear_cache()
                    pid = candidate.get_process_id()
                    if pid not in observations["accessible_app_pids"] and len(observations["accessible_app_pids"]) < 8:
                        observations["accessible_app_pids"].append(pid)
                    if pid not in observations["accessibility_attribute_reads"]:
                        reads = observe_accessibility_attributes(candidate, widgets)
                        if reads:
                            observations["accessibility_attribute_reads"][pid] = reads
                    controls = workspace_buttons(candidate, widgets, api)
                    buttons = [node for node in controls if widgets.ready(node, api)]
                    states = {"nodes_observed": sum(1 for _node in widgets.descendants(candidate, limit=8192)),
                              "run_sector_controls": len(controls), "ready_run_sector_controls": len(buttons),
                              "control_states": [{flag: node.getState().contains(getattr(api, "STATE_" + flag.upper()))
                                                  for flag in ["showing", "enabled", "sensitive"]} for node in controls[:2]]}
                    if states not in observations["workspace_observations"] and len(observations["workspace_observations"]) < 8:
                        observations["workspace_observations"].append(states)
                    if len(buttons) == 1:
                        application = candidate
                        break
            except (FileNotFoundError, ProcessLookupError, *widgets.READ_ERRORS):
                continue
        if application is not None:
            break
        time.sleep(0.25)
    with launch_log.open("rb") as stream:
        stream.seek(0, os.SEEK_END)
        observations["private_child_log_bytes"] = stream.tell()
        stream.seek(max(0, stream.tell() - 16384))
        text = stream.read(16384).decode(errors="replace").casefold()
    observations["private_child_log_flags"] = {
        "display_error": any(label in text for label in ["missing x server", "cannot open display", "unable to open x display", "authorization required"]),
        "sandbox_error": any(label in text for label in ["no usable sandbox", "failed to move to new namespace", "setuid_sandbox_host"]),
        "missing_library": "error while loading shared libraries" in text,
        "permission_error": any(label in text for label in ["permission denied", "eacces"])}
    observations["owned_installed_processes"] = []
    for process in Path("/proc").iterdir():
        try:
            if (process.name.isdecimal() and process.stat().st_uid == os.getuid()
                    and (process / "exe").resolve(strict=True) == Path("/opt/atom-planner/atom-desktop")):
                observations["owned_installed_processes"].append(int(process.name))
                if len(observations["owned_installed_processes"]) == 8:
                    break
        except (FileNotFoundError, ProcessLookupError, PermissionError):
            continue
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
    open_file_menu(application, widgets, api, observations)
    deadline = time.monotonic() + 15
    quit_invoked = False
    while time.monotonic() < deadline:
        while context.pending():
            context.iteration(False)
        application.clear_cache()
        button = quit_menu_control(application, widgets, api, observations)
        if button is not None:
            activate_quit_menu(button, widgets, observations)
            quit_invoked = True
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
              "software_observations": [],
              "package_open_requests": 0, "software_warmup_observations": [],
              "software_gtk4_verified": True, "release_offer_postponements": 0,
              "password_entry_write_requests": 0, "password_entry_updated": False,
              "ready_password_entry_counts": [], "ready_authenticate_counts": [], "owned_accessible_applications": []}
    log = (Path.home() / ".cache/atom-qualification-software.log").open("w")
    launcher = None
    package_client = None
    last_tree = []
    def submit_focused(pid):
        request = candidate.parent / "authentication-enter-request.json"
        pending = request.with_suffix(".pending")
        payload = {"nonce": args.nonce, "kind": "authentication-enter", "pid": pid, "entry_focused": True}
        with os.fdopen(os.open(pending, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as stream:
            json.dump(payload, stream)
        assert not request.exists()
        pending.rename(request)
        reply = candidate.parent / "authentication-enter-reply.json"
        deadline = time.monotonic() + 60
        while time.monotonic() < deadline:
            if reply.exists():
                result = json.loads(reply.read_text())
                if result.get("nonce") != args.nonce or not result.get("input_sent"):
                    raise AuthenticationActionError("Owned keyboard adapter did not submit authentication")
                return
            time.sleep(0.1)
        raise AuthenticationActionError("Owned keyboard adapter did not acknowledge authentication")
    def open_package():
        nonlocal package_client
        package_client = subprocess.Popen(["gnome-software", "--local-filename=" + str(candidate)],
                                    stdin=subprocess.DEVNULL, stdout=log, stderr=log)
    try:
        deadline = time.monotonic() + 480
        launcher = subprocess.Popen(["gnome-software"], stdin=subprocess.DEVNULL, stdout=log, stderr=log)
        context = GLib.MainContext.default()
        while time.monotonic() < deadline:
            while context.pending():
                context.iteration(False)
            installed = command("dpkg-query", "-W", "-f=${Status}\t${Version}", "atom-planner")
            if installed.returncode == 0 and installed.stdout.strip() == "install ok installed\t" + args.version:
                assert result["install_button_activations"] == 1
                assert result["package_open_requests"] == 1
                executable = Path("/opt/atom-planner/atom-desktop")
                assert executable.is_file() and executable.stat().st_uid == 0
                assert not Path("/opt/atom-planner/chrome-sandbox").exists()
                tools = command("sh", "-c", 'for tool in node npm go git docker cc gcc; do command -v "$tool" && true; done; true').stdout.splitlines()
                assert not tools, "Developer tools appeared during GUI install"
                assert command("dpkg", "--audit").stdout.strip() == ""
                dependencies = command("dpkg-query", "-W", "-f=${Depends}", "atom-planner")
                assert dependencies.returncode == 0 and dependencies.stdout.strip(), "Installed package dependencies were not available"
                libraries = command("dpkg-query", "-W", "-f=${Package}\t${Version}\n", "libgtk-4-1", "libgtk-3-0t64",
                                    "xdg-desktop-portal", "xdg-desktop-portal-gnome", "xdg-desktop-portal-gtk", "cups", "printer-driver-cups-pdf")
                result.update(result="GRAPHICAL_INSTALL_PASS", installed_version=args.version,
                              graphical_installation_verified=True,
                              root_owned_executable=True, developer_tools_found=tools,
                              dependency_audit_empty=True, installed_dependencies=dependencies.stdout.strip().split(", "),
                              runtime_packages=libraries.stdout.splitlines())
                if args.default_launch:
                    result["default_launch_observations"] = {}
                    result["default_launch"] = default_launch(widgets, pyatspi, context, result["default_launch_observations"])
                break
            observed = []
            for application in pyatspi.Registry.getDesktop(0):
                try:
                    pid = application.get_process_id()
                    process = Path(f"/proc/{pid}")
                    if process.stat().st_uid != os.getuid():
                        continue
                    executable = str((process / "exe").resolve(strict=True))
                    identity = {"pid": pid, "application": application.name, "executable": executable}
                    if identity not in result["owned_accessible_applications"] and len(result["owned_accessible_applications"]) < 16:
                        result["owned_accessible_applications"].append(identity)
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
                    tree = []
                    if not result["password_entry_write_requests"]:
                        tree = widgets.snapshot(application, limit=8192 if executable == "/usr/bin/gnome-software" else 768)
                        observed.extend(tree[:20] + tree[-100:])
                    if executable == "/usr/bin/gnome-software" and not result["install_button_activations"]:
                        if not advance_package_open(application, widgets, pyatspi, result, open_package):
                            continue
                        controls = software_install_controls(application, widgets, pyatspi)
                        for node in controls:
                            state = node.getState()
                            flags = {name: state.contains(getattr(pyatspi, "STATE_" + name.upper())) for name in ["showing", "visible", "enabled", "sensitive"]}
                            if flags not in result["button_state_observations"]:
                                result["button_state_observations"].append(flags)
                        buttons = [node for node in controls if widgets.gtk4_ready(node, pyatspi)]
                        if len(buttons) not in result["ready_install_counts"]:
                            result["ready_install_counts"].append(len(buttons))
                        package_label = any(row["name"].startswith("A.T.O.M") for row in tree)
                        scene = {"nodes_observed": len(tree), "install_controls": len(controls),
                                 "ready_install_controls": len(buttons), "package_label_present": package_label}
                        if scene not in result["software_observations"] and len(result["software_observations"]) < 8:
                            result["software_observations"].append(scene)
                        if len(buttons) == 1 and package_label:
                            # Set before action: destruction of the widget must
                            # never cause a second installation request.
                            result["install_button_activations"] = 1
                            assert widgets.activate(buttons[0]), "Install button refused its action"
                    elif executable != "/usr/bin/gnome-software" and result["install_button_activations"]:
                        # Clear before any write request, including a widget
                        # failure after partially accepting native text.
                        last_tree = []
                        advance_authentication(application, widgets, pyatspi, password, result, submit_focused=submit_focused)
                except (FileNotFoundError, ProcessLookupError, *widgets.READ_ERRORS):
                    # A read-only observation may race a destroyed widget.
                    # Action counters survive and prohibit blind replay.
                    continue
            if observed and not result["password_entry_write_requests"]:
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
        try:
            result["software_client"] = software_log_observation(log.name, package_client.poll() if package_client else None)
            result["software_warmup_client_exit_code"] = launcher.poll() if launcher else None
        except OSError:
            result["software_client"] = {"observation_available": False}
    print(json.dumps(result))
    return 0 if result["result"] == "GRAPHICAL_INSTALL_PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
