#!/usr/bin/env python3
"""Owned fresh Ubuntu/GNOME installation and functional qualification fixture."""

import hashlib
import json
import os
from pathlib import Path
import platform
import re
import secrets
import signal
import shlex
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time

ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / "desktop/test-results"
DESKTOP_VARIABLES = ("DISPLAY", "WAYLAND_DISPLAY", "XAUTHORITY", "XDG_CURRENT_DESKTOP", "XDG_SESSION_TYPE", "GDMSESSION", "DESKTOP_SESSION")


def gdm_configuration(user, session_type):
    assert user == "atom-ci", "Unexpected fresh-guest account"
    assert session_type in ("wayland", "x11"), "Unexpected requested GNOME display session"
    wayland = "true" if session_type == "wayland" else "false"
    return f"[daemon]\nAutomaticLoginEnable=true\nAutomaticLogin={user}\nWaylandEnable={wayland}\n"


def desktop_environment(exported, uid, session_type):
    """Use only the owned graphical session, never SSH's display guesses."""
    assert session_type in ("wayland", "x11")
    selected = {key: value for key, value in exported.items() if key in DESKTOP_VARIABLES}
    assert all(isinstance(value, str) and value and "\0" not in value and len(value) <= 4096 for value in selected.values())
    selected["XDG_SESSION_TYPE"] = session_type
    assert "GNOME" in selected.get("XDG_CURRENT_DESKTOP", "").upper().split(":")
    if "DISPLAY" in selected:
        assert re.fullmatch(r":[0-9]+(?:\.[0-9]+)?", selected["DISPLAY"])
    if session_type == "wayland":
        assert selected.get("WAYLAND_DISPLAY")
        display = Path(selected["WAYLAND_DISPLAY"])
        assert (display.parent == Path(".") or display.parent == Path(f"/run/user/{uid}"))
    else:
        assert selected.get("DISPLAY")
        selected.pop("WAYLAND_DISPLAY", None)
    if "XAUTHORITY" in selected:
        authority = Path(selected["XAUTHORITY"])
        assert authority.is_absolute() and ".." not in authority.parts
        assert any(authority.is_relative_to(base) for base in [Path(f"/run/user/{uid}"), Path("/home/atom-ci")])
    return {**selected, "DBUS_SESSION_BUS_ADDRESS": f"unix:path=/run/user/{uid}/bus",
            "XDG_RUNTIME_DIR": f"/run/user/{uid}", "LANG": "C.UTF-8"}


def cloud_init_observation(response, service=""):
    try:
        status = json.loads(response.stdout)
    except (ValueError, TypeError):
        status = None
    serialized = json.dumps(status).casefold() if isinstance(status, dict) else ""
    allowed = {"ActiveState", "SubState", "Result", "ExecMainCode", "ExecMainStatus"}
    gdm = {}
    for line in service.splitlines():
        key, separator, value = line.partition("=")
        if separator and key in allowed and re.fullmatch(r"[A-Za-z0-9_-]{1,64}", value):
            gdm[key] = value
    return {"exit_code": response.returncode, "json_status_parsed": isinstance(status, dict),
            "package_stage_mentioned": any(name in serialized for name in ["package-update-upgrade-install", "package_update_upgrade_install"]),
            "user_scripts_mentioned": any(name in serialized for name in ["scripts-user", "scripts_user"]),
            "gdm_service": gdm}


def progress(result, phase):
    result["phase"] = phase
    (OUTPUT / "fresh-gnome-baseline.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"phase": phase}), flush=True)


def run(*args, timeout=60, input=None, check=True):
    process = subprocess.run(args, cwd=ROOT, text=True, input=input, capture_output=True, timeout=timeout)
    if check and process.returncode:
        # Do not include private bootstrap configuration, passwords or SSH keys.
        raise RuntimeError(f"{Path(args[0]).name} exited {process.returncode}: {process.stderr[-1200:]}")
    return process


def free_port():
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        return listener.getsockname()[1]


class Guest:
    def __init__(self):
        self.expected_session = os.environ.get("ATOM_FRESH_GNOME_SESSION", "wayland")
        gdm_configuration("atom-ci", self.expected_session)
        parent = Path(os.environ["RUNNER_TEMP"]).resolve()
        self.workspace = Path(tempfile.mkdtemp(prefix="atom-fresh-gnome-", dir=parent))
        self.transport = self.workspace / "transport"
        self.share = self.workspace / "share"
        self.transport.mkdir(mode=0o700)
        self.share.mkdir(mode=0o700)
        self.uid = os.getuid()
        self.user = "atom-ci"
        self.port = free_port()
        self.process = None
        self.log = None
        self.inhibitor = None
        self.inhibitor_log = None
        self.monitor = self.transport / "qmp.sock"
        self.key = self.transport / "id_ed25519"
        self.marker = secrets.token_hex(24)
        self.identity = json.loads((ROOT / "desktop/test/fresh-gnome-image.json").read_text())
        self.ssh_args = ["ssh", "-F", "/dev/null", "-p", str(self.port), "-i", str(self.key),
                         "-o", "IdentitiesOnly=yes", "-o", "BatchMode=yes", "-o", "ConnectTimeout=4",
                         "-o", "StrictHostKeyChecking=accept-new", "-o", "LogLevel=ERROR",
                         "-o", f"UserKnownHostsFile={self.transport / 'known_hosts'}", f"{self.user}@127.0.0.1"]

    def ssh(self, *args, timeout=30, check=True, input=None):
        if not self.process or self.process.poll() is not None:
            raise RuntimeError("Owned guest process is not running")
        return run(*self.ssh_args, shlex.join(args), timeout=timeout, check=check, input=input)

    def qmp(self, execute, arguments=None):
        with socket.socket(socket.AF_UNIX) as channel:
            channel.settimeout(10)
            channel.connect(str(self.monitor))
            stream = channel.makefile("rwb")
            assert "QMP" in json.loads(stream.readline())
            for request in [{"execute": "qmp_capabilities", "id": "capabilities"},
                            {"execute": execute, "arguments": arguments or {}, "id": "command"}]:
                stream.write((json.dumps(request) + "\n").encode())
                stream.flush()
                deadline = time.monotonic() + 10
                while time.monotonic() < deadline:
                    reply = json.loads(stream.readline())
                    if reply.get("id") == request["id"]:
                        if "error" in reply:
                            raise RuntimeError("QMP command rejected")
                        break
                else:
                    raise RuntimeError("QMP acknowledgement timed out")
            return reply.get("return")

    def prepare(self):
        url = self.identity["url"]
        assert url == "https://cloud-images.ubuntu.com/noble/20261017/noble-server-cloudimg-amd64.img"
        base = self.transport / "base.img"
        run("curl", "--fail", "--silent", "--show-error", "--location", "--retry", "3", url, "--output", str(base), timeout=600)
        with base.open("rb") as image:
            digest = hashlib.file_digest(image, "sha256").hexdigest()
        assert digest == self.identity["sha256"], "Official image checksum mismatch"
        run("qemu-img", "create", "-f", "qcow2", "-F", "qcow2", "-b", str(base), str(self.transport / "guest.qcow2"), "24G")
        run("ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(self.key))
        password = secrets.token_hex(16)
        hashed = run("openssl", "passwd", "-6", "-stdin", input=password + "\n").stdout.strip()
        password_file = self.transport / "password"
        password_file.write_text(password)
        password_file.chmod(0o600)
        home = f"/home/{self.user}"
        gdm_config = gdm_configuration(self.user, self.expected_session)
        blocked_hosts = "\n0.0.0.0 tile.openstreetmap.org a.tile.openstreetmap.org b.tile.openstreetmap.org c.tile.openstreetmap.org\n"
        configure = (
            "from pathlib import Path\nimport os, json\n"
            f"home=Path({home!r})\n"
            f"Path('/etc/atom-fresh-gnome-ci.json').write_text({json.dumps({'uid': self.uid, 'user': self.user, 'nonce': self.marker})!r})\n"
            "(home/'.config').mkdir(exist_ok=True)\n"
            "(home/'.config/gnome-initial-setup-done').write_text('yes')\n"
            f"os.chown(home/'.config', {self.uid}, {self.uid})\n"
            f"os.chown(home/'.config/gnome-initial-setup-done', {self.uid}, {self.uid})\n"
            f"Path('/etc/gdm3/custom.conf').write_text({gdm_config!r})\n"
            "with open('/etc/hosts','a') as hosts:\n"
            f" hosts.write({blocked_hosts!r})\n"
        )
        config = {
            "users": [{"name": self.user, "uid": self.uid, "groups": ["adm", "sudo"], "shell": "/bin/bash",
                       "sudo": ["ALL=(ALL) NOPASSWD:ALL"], "lock_passwd": False, "hashed_passwd": hashed,
                       "ssh_authorized_keys": [self.key.with_suffix(".pub").read_text().strip()]}],
            "ssh_pwauth": False, "package_update": True, "package_upgrade": True,
            "apt": {"conf": 'Acquire::Retries "3"; APT::Update::Error-Mode "any";'},
            "packages": ["ubuntu-desktop-minimal", "gnome-software", "packagekit", "python3-pyatspi", "python3-gi", "dbus-x11",
                         "cups", "cups-client", "printer-driver-cups-pdf"],
            "mounts": [["atomshare", str(self.share), "9p", "trans=virtio,version=9p2000.L,msize=1048576,_netdev,nofail", "0", "0"]],
            # Git ships in this cloud base. Remove it before any app acceptance;
            # runtime libraries and the ordinary GNOME manager remain installed.
            "runcmd": [["apt-get", "purge", "-y", "git", "git-man"], ["python3", "-c", configure],
                       ["systemctl", "enable", "--now", "cups"],
                       ["lpadmin", "-p", "AtomQualification", "-E", "-v", "cups-pdf:/", "-P", "/usr/share/ppd/cups-pdf/CUPS-PDF_opt.ppd", "-o", "printer-is-shared=false", "-D", "AtomQualification"],
                       ["lpadmin", "-d", "AtomQualification"],
                       ["systemctl", "set-default", "graphical.target"], ["systemctl", "enable", "--now", "gdm3"]],
        }
        (self.transport / "user-data").write_text("#cloud-config\n" + json.dumps(config))
        (self.transport / "meta-data").write_text(json.dumps({"instance-id": "atom-" + secrets.token_hex(12), "local-hostname": "atom-gnome-ci"}))
        network = {"version": 2, "ethernets": {"qualified": {"match": {"name": "en*"}, "dhcp4": True}}}
        (self.transport / "network-config").write_text(json.dumps(network))
        run("cloud-localds", "--network-config=" + str(self.transport / "network-config"),
            str(self.transport / "seed.img"), str(self.transport / "user-data"), str(self.transport / "meta-data"))

    def start(self):
        device = Path("/dev/kvm").stat()
        self.kvm_at_launch = {"uid": os.getuid(), "effective_uid": os.geteuid(), "gid": os.getgid(),
                              "supplementary_gids": os.getgroups(), "device_owner": device.st_uid,
                              "device_group": device.st_gid, "device_mode": oct(device.st_mode & 0o777),
                              "accessible": os.access("/dev/kvm", os.R_OK | os.W_OK)}
        assert self.kvm_at_launch["accessible"], "KVM device access unavailable at guest launch"
        self.log = (self.transport / "qemu.stderr").open("w")
        self.process = subprocess.Popen([
            "qemu-system-x86_64", "-name", "atom-fresh-gnome-owned", "-machine", "q35,accel=kvm", "-cpu", "host",
            "-smp", "4", "-m", "9216M", "-nodefaults", "-display", "none", "-boot", "order=c",
            "-device", "virtio-vga,xres=1600,yres=1200", "-device", "qemu-xhci", "-device", "usb-kbd", "-device", "usb-tablet",
            "-drive", f"file={self.transport / 'guest.qcow2'},format=qcow2,if=virtio,cache=none,discard=unmap",
            "-drive", f"file={self.transport / 'seed.img'},format=raw,if=virtio,readonly=on",
            "-netdev", f"user,id=net0,hostfwd=tcp:127.0.0.1:{self.port}-:22", "-device", "virtio-net-pci,netdev=net0",
            "-virtfs", f"local,path={self.share},mount_tag=atomshare,security_model=none",
            "-serial", f"file:{self.transport / 'serial.log'}", "-monitor", "none",
            "-qmp", f"unix:{self.monitor},server=on,wait=off"],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=self.log)
        self.wait_ssh()

    def wait_ssh(self, different_boot=None):
        deadline = time.monotonic() + 240
        while time.monotonic() < deadline:
            if self.process.poll() is not None:
                raise RuntimeError("Owned QEMU exited: " + (self.transport / "qemu.stderr").read_text()[-1200:])
            answer = self.ssh("cat", "/proc/sys/kernel/random/boot_id", check=False)
            if answer.returncode == 0 and answer.stdout.strip() and answer.stdout.strip() != different_boot:
                return answer.stdout.strip()
            time.sleep(1)
        raise RuntimeError("Fresh guest SSH/boot acknowledgement timed out")

    def baseline(self):
        initialization = self.ssh("sudo", "-n", "cloud-init", "status", "--wait", "--format", "json", timeout=1800, check=False)
        self.preparation_observations = cloud_init_observation(initialization)
        if initialization.returncode:
            try:
                service = self.ssh("systemctl", "show", "gdm3", "--property=ActiveState,SubState,Result,ExecMainCode,ExecMainStatus", check=False)
                self.preparation_observations = cloud_init_observation(initialization, service.stdout)
            except Exception:
                pass
            raise RuntimeError(f"Guest cloud-init failed with exit {initialization.returncode}; see bounded preparation observations")
        initial_boot = self.wait_ssh()
        reboot = self.ssh("sudo", "-n", "systemctl", "reboot", check=False)
        assert reboot.returncode in [0, 255], "Guest reboot request failed"
        self.wait_ssh(different_boot=initial_boot)
        # Require an actual logged-in GNOME user session, not a display server
        # or greeter alone. Never force a hidden app to become visible.
        deadline = time.monotonic() + 180
        session = None
        while time.monotonic() < deadline:
            session = None
            # Each SSH observation creates a short-lived login session. Query
            # the actual local seat instead, and tolerate its setup transition
            # disappearing between read-only observations within the same bound.
            active = self.ssh("loginctl", "show-seat", "seat0", "-p", "ActiveSession", "--value", check=False)
            if active.returncode == 0 and active.stdout.strip():
                details = self.ssh("loginctl", "show-session", active.stdout.strip(), "-p", "Active", "-p", "Type", "-p", "Class", "-p", "Name", check=False)
                values = dict(line.split("=", 1) for line in details.stdout.splitlines() if "=" in line)
                if (details.returncode == 0 and values.get("Name") == self.user and values.get("Active") == "yes"
                        and values.get("Class") == "user" and values.get("Type") == self.expected_session):
                    session = {"seat": "seat0", "type": values["Type"], "active": True, "class": "user"}
            shell = self.ssh("pgrep", "-u", str(self.uid), "-x", "gnome-shell", check=False)
            if session and shell.returncode == 0:
                break
            time.sleep(1)
        if not session or shell.returncode:
            raise RuntimeError(f"The requested logged-in full GNOME {self.expected_session} session did not become ready")
        installed = self.ssh("dpkg-query", "-W", "-f=${Package}\t${Version}\n", "gnome-shell", "gnome-software", "gdm3", "ubuntu-session").stdout
        tools = self.ssh("sh", "-c", "for tool in node npm go git docker cc gcc; do command -v \"$tool\" && true; done; true").stdout.splitlines()
        assert not tools, "Developer tool unexpectedly present in fresh guest: " + ", ".join(tools)
        assert self.ssh("id", "-u").stdout.strip() == str(self.uid)
        fixture_fs = self.ssh("findmnt", "--noheadings", "--output", "FSTYPE", "--target", str(self.share)).stdout.strip()
        assert fixture_fs == "9p", "Private fixture share was not mounted"
        app = self.ssh("dpkg-query", "-W", "-f=${Status}", "atom-planner", check=False)
        assert app.returncode != 0 or "install ok installed" not in app.stdout, "Guest already contains the app"
        self.qmp("screendump", {"filename": str(self.transport / "desktop.ppm")})
        from PIL import Image
        frame = Image.open(self.transport / "desktop.ppm")
        assert frame.width >= 1440 and frame.height >= 950, "Guest display cannot fit the unchanged network viewport"
        frame.save(OUTPUT / "fresh-gnome-baseline.png")
        self.session_type = session["type"]
        return {"gnome_session": session, "kernel": self.ssh("uname", "-r").stdout.strip(),
                "os_release": self.ssh("cat", "/etc/os-release").stdout,
                "packages": installed.splitlines(), "developer_tools_found": tools,
                "display_pixels": {"width": frame.width, "height": frame.height}, "fixture_share_fs": fixture_fs,
                "app_preinstalled": False, "reboot_after_vendor_updates": True}

    def authentication_keyboard(self, installer, stopped, receipt):
        request = installer / "authentication-enter-request.json"
        while not stopped.wait(0.1):
            if request.exists():
                break
        else:
            return
        reply = {"nonce": self.marker, "input_requests": 0, "input_sent": False, "stage": "request ownership"}
        try:
            metadata = request.lstat()
            assert not request.is_symlink() and metadata.st_uid == self.uid and metadata.st_mode & 0o777 == 0o600
            reply["stage"] = "request identity"
            payload = json.loads(request.read_text())
            assert payload == {"nonce": self.marker, "kind": "authentication-enter", "pid": payload.get("pid"), "entry_focused": True}
            assert type(payload["pid"]) is int and payload["pid"] > 0
            reply["stage"] = "owned QEMU identity"
            assert self.qmp("query-name") == {"name": "atom-fresh-gnome-owned"}
            reply["stage"] = "native frame capture"
            frame = self.transport / "authentication-enter.ppm"
            self.qmp("screendump", {"filename": str(frame)})
            from PIL import Image
            image = Image.open(frame)
            reply["stage"] = "display geometry"
            assert image.size == (1600, 1200)
            png = self.transport / "authentication-enter.png"
            image.save(png)
            reply["stage"] = "native authentication labels"
            # The focused native modal is a uniform text block. Sparse-text
            # segmentation misses its smaller labels in the retained frame.
            observed = run("tesseract", str(png), "stdout", "--psm", "6", timeout=10).stdout
            labels = {"".join(char for char in word.casefold() if char.isalpha()) for word in observed.split()}
            required = {"authentication", "required", "authenticate", "cancel", "atomci", "untrusted", "software"}
            reply["native_label_presence"] = {label: label in labels for label in sorted(required)}
            assert required <= labels
            reply["native_authentication_prompt_observed"] = True
            reply["input_requests"] = 1
            reply["stage"] = "single native Enter"
            self.qmp("send-key", {"keys": [{"type": "qcode", "data": "ret"}], "hold-time": 100})
            reply["input_sent"] = True
            reply["stage"] = "native Enter acknowledged"
        except Exception as error:
            reply["failure_type"] = type(error).__name__
        finally:
            receipt.update({key: value for key, value in reply.items() if key != "nonce"})
            target = installer / "authentication-enter-reply.json"
            pending = target.with_suffix(".pending")
            with os.fdopen(os.open(pending, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as stream:
                json.dump(reply, stream)
            pending.rename(target)

    def graphical_install(self):
        version = (ROOT / "VERSION").read_text().strip()
        package_root = ROOT / "desktop/build/packages" / f"atom-{version}-linux-x64-internal-unsigned"
        metadata = json.loads((package_root / "deb.json").read_text())
        assert metadata["commit"] == run("git", "rev-parse", "HEAD").stdout.strip()
        candidate = package_root / metadata["artifact"]["file"]
        with candidate.open("rb") as stream:
            assert hashlib.file_digest(stream, "sha256").hexdigest() == metadata["artifact"]["sha256"]
        installer = self.share / "installer"
        installer.mkdir(mode=0o700)
        shutil.copyfile(candidate, installer / candidate.name)
        for name in ["fresh-gnome-gui.py", "native-dialog-driver.py", "fresh-gnome-file-dialog.py"]:
            shutil.copyfile(ROOT / "desktop/test" / name, installer / name)
        # Query the already-running user manager through its typed property.
        # Shell unit settings supply per-unit values; the manager's current
        # display values win. Filter inside the guest before returning anything.
        shell_ids = self.ssh("pgrep", "-u", str(self.uid), "-x", "gnome-shell").stdout.split()
        assert len(shell_ids) == 1, "Expected one owned GNOME Shell for display context"
        inspect = """import json
import os
from pathlib import Path
from gi.repository import Gio
proxy=Gio.DBusProxy.new_for_bus_sync(Gio.BusType.SESSION,Gio.DBusProxyFlags.DO_NOT_AUTO_START,None,
 'org.freedesktop.systemd1','/org/freedesktop/systemd1','org.freedesktop.systemd1.Manager',None)
value=proxy.get_cached_property('Environment'); assert value is not None
allowed=%r
process=Path('/proc/%d')
assert process.stat().st_uid==os.getuid() and (process/'exe').resolve()==Path('/usr/bin/gnome-shell')
selected={}
assignments=[item.decode(errors='replace') for item in (process/'environ').read_bytes().split(b'\\0')]+value.unpack()
for assignment in assignments:
 key,separator,text=assignment.partition('=')
 if separator and key in allowed: selected[key]=text
print(json.dumps(selected))""" % (DESKTOP_VARIABLES, int(shell_ids[0]))
        exported = self.ssh("env", f"DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/{self.uid}/bus",
                            f"XDG_RUNTIME_DIR=/run/user/{self.uid}", "python3", "-c", inspect).stdout
        self.desktop_environment = desktop_environment(json.loads(exported), self.uid, self.session_type)
        environment = ["env", "-u", "DISPLAY", "-u", "WAYLAND_DISPLAY", "-u", "XAUTHORITY",
                       *[f"{key}={value}" for key, value in self.desktop_environment.items()]]
        self.ssh(*environment, "gsettings", "set", "org.gnome.desktop.interface", "toolkit-accessibility", "true")
        # AT-SPI actions do not generate physical input activity. Hold the
        # standard session inhibitor in one owned foreground SSH process,
        # retaining the actual GNOME environment across all qualification cases.
        # No system/user unit or screen-lock/security policy is changed.
        app_id = "atom-qualification-" + self.marker[:8]
        self.inhibitor_log = (self.transport / "idle-inhibitor.log").open("w")
        self.inhibitor = subprocess.Popen([*self.ssh_args, shlex.join([
            *environment, "gnome-session-inhibit", "--app-id", app_id, "--inhibit", "idle",
            "--reason", "Owned unattended A.T.O.M qualification", "sleep", "1800"])],
            stdin=subprocess.DEVNULL, stdout=self.inhibitor_log, stderr=self.inhibitor_log)
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            if self.inhibitor.poll() is not None:
                raise RuntimeError("Owned GNOME inhibitor exited: " + (self.transport / "idle-inhibitor.log").read_text()[-800:])
            registered = self.ssh(*environment, "gnome-session-inhibit", "--list", timeout=10, check=False)
            if registered.returncode == 0 and any(line.startswith(app_id + ": ") and "(idle)" in line for line in registered.stdout.splitlines()):
                break
            time.sleep(0.2)
        else:
            raise RuntimeError("Owned GNOME session idle inhibitor did not register")
        # A passive early frame preserves visible first-run/modal state if
        # unattended widget navigation stalls. Cancel the timer on early exit
        # and join before any monitor/disk cleanup; never act on the image.
        stop_observation = threading.Event()
        early_observation = {}
        def observe_first_minute():
            if stop_observation.wait(60):
                return
            try:
                self.qmp("screendump", {"filename": str(self.transport / "installer-early.ppm")})
                from PIL import Image
                Image.open(self.transport / "installer-early.ppm").save(OUTPUT / "fresh-gnome-install-first-minute.png")
                early_observation["captured"] = True
            except Exception as error:
                early_observation["failure_type"] = type(error).__name__
        observer = threading.Thread(target=observe_first_minute, daemon=True)
        keyboard_receipt = {}
        keyboard = threading.Thread(target=self.authentication_keyboard, args=(installer, stop_observation, keyboard_receipt), daemon=True)
        observer.start()
        keyboard.start()
        # The fixture password travels only over private stdin, never argv/logs.
        try:
            response = self.ssh(*environment, "python3", str(installer / "fresh-gnome-gui.py"),
                                "--candidate", str(installer / candidate.name), "--nonce", self.marker,
                                "--version", version, "--default-launch", timeout=840, check=False,
                                input=(self.transport / "password").read_text() + "\n")
        finally:
            stop_observation.set()
            observer.join(timeout=35)
            keyboard.join(timeout=35)
            assert not observer.is_alive(), "Owned passive GUI observation did not finish"
            assert not keyboard.is_alive(), "Owned authentication keyboard adapter did not finish"
        try:
            receipt = json.loads(response.stdout)
        except json.JSONDecodeError:
            diagnostic = response.stderr[-1200:].replace((self.transport / "password").read_text(), "[redacted]")
            receipt = {"result": "FAIL", "failure": "Guest helper did not return JSON", "helper_stderr": diagnostic}
        receipt["passive_first_minute_observation"] = early_observation
        receipt["authentication_keyboard"] = keyboard_receipt
        receipt["desktop_session_environment"] = {"source": "owned Shell unit plus user manager Environment and active seat0 type",
            "type": self.desktop_environment["XDG_SESSION_TYPE"], "display": self.desktop_environment.get("DISPLAY"),
            "wayland_display": self.desktop_environment.get("WAYLAND_DISPLAY"), "xauthority_supplied": "XAUTHORITY" in self.desktop_environment}
        receipt["unattended_session_idle_inhibitor"] = True
        receipt["package"] = {"commit": metadata["commit"], "version": version, "artifact": metadata["artifact"]}
        (OUTPUT / "fresh-gnome-install.json").write_text(json.dumps(receipt, indent=2) + "\n")
        self.qmp("screendump", {"filename": str(self.transport / "installer.ppm")})
        from PIL import Image
        Image.open(self.transport / "installer.ppm").save(OUTPUT / "fresh-gnome-install.png")
        assert response.returncode == 0 and receipt.get("result") == "GRAPHICAL_INSTALL_PASS", "Fresh graphical install/default-launch stage did not pass; see scoped receipt"
        return receipt

    def functional_smoke(self):
        control = self.transport / "automation.json"
        assert self.session_type == self.expected_session, "Actual GNOME display session differs from the requested qualification"
        control.write_text(json.dumps({"uid": self.uid, "user": self.user, "port": self.port, "nonce": self.marker,
                                       "desktop_environment": self.desktop_environment, "requested_session": self.expected_session}))
        control.chmod(0o600)
        response = run("node", "desktop/test/fresh-gnome-smoke.mjs", str(control), str(self.share), timeout=900, check=False)
        receipt = json.loads((OUTPUT / "fresh-gnome-smoke.json").read_text())
        if response.returncode or receipt.get("result") != "PASS":
            try:
                output = OUTPUT / "fresh-gnome-smoke-failure.png"
                if not output.exists():
                    frame = self.transport / "functional-failure.ppm"
                    self.qmp("screendump", {"filename": str(frame)})
                    from PIL import Image
                    Image.open(frame).save(output)
                receipt["failure_frame_captured"] = True
            except Exception:
                receipt["failure_frame_captured"] = False
            (OUTPUT / "fresh-gnome-smoke.json").write_text(json.dumps(receipt, indent=2) + "\n")
        assert response.returncode == 0 and receipt.get("result") == "PASS", "Fresh installed functional smoke failed; see scoped receipt"
        return {"result": receipt["result"], "scope": receipt["scope"], "source_commit": receipt["source_commit"]}

    def close(self):
        if self.inhibitor and self.inhibitor.poll() is None:
            self.inhibitor.terminate()
            try:
                self.inhibitor.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.inhibitor.kill()
                self.inhibitor.wait(timeout=5)
        inhibitor_exited = self.inhibitor is None or self.inhibitor.poll() is not None
        if self.inhibitor_log:
            self.inhibitor_log.close()
        if self.process and self.process.poll() is None:
            try:
                self.qmp("quit")
                self.process.wait(timeout=10)
            except Exception:
                self.process.terminate()
                try:
                    self.process.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    self.process.kill()
                    self.process.wait(timeout=5)
        exited = self.process is None or self.process.poll() is not None
        if self.log:
            self.log.close()
        stat = self.workspace.lstat()
        assert self.workspace.name.startswith("atom-fresh-gnome-") and not self.workspace.is_symlink() and stat.st_uid == os.getuid()
        shutil.rmtree(self.workspace)
        return exited and inhibitor_exited and not self.workspace.exists()

    def boot_observation(self):
        serial = self.transport / "serial.log"
        if not serial.exists():
            return {"serial_output_present": False}
        # Only fixed diagnostic booleans leave the private transport directory.
        # Never copy cloud-init user data, credentials or arbitrary console text.
        with serial.open("rb") as stream:
            start = stream.read(65536)
            stream.seek(max(0, serial.stat().st_size - 65536))
            text = (start + stream.read()).decode(errors="replace")
        return {"serial_output_present": True, "kernel_banner_observed": "Linux version" in text,
                "cloud_init_observed": "Cloud-init" in text, "kernel_panic_observed": "Kernel panic" in text,
                "no_bootable_device_observed": "No bootable device" in text}


def main():
    if (os.environ.get("GITHUB_ACTIONS") != "true" or os.environ.get("RUNNER_ENVIRONMENT") != "github-hosted"
            or sys.platform != "linux" or platform.machine() != "x86_64" or os.getuid() < 1001):
        raise SystemExit("Fresh GNOME baseline requires an ordinary hosted Ubuntu x86_64 runner")
    assert Path("/etc/os-release").read_text().find('VERSION_ID="24.04"') >= 0
    assert os.cpu_count() >= 4 and os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") >= 12 * 1024**3, "VM preparation host resources unavailable"
    OUTPUT.mkdir(parents=True, exist_ok=True)
    result = {"source_commit": run("git", "rev-parse", "HEAD").stdout.strip(),
              "source_dirty": bool(run("git", "status", "--porcelain").stdout.strip()),
              "scope": "Fresh full Ubuntu GNOME preparation, actual graphical installation/default launch and installed functional/native-file smoke. Full D11, physical input/presentation, performance and distribution acceptance remain separate.",
              "guest_resources": {"vcpus": 4, "memory_MiB": 9216}, "application_qualified": False, "phase": "prepare"}
    guest = Guest()
    result["requested_session"] = guest.expected_session
    try:
        assert not result["source_dirty"]
        result["official_image"] = guest.identity
        progress(result, "download and verify official base; private seed preparation")
        guest.prepare()
        progress(result, "boot")
        guest.start()
        progress(result, "GNOME and current vendor updates")
        result["baseline"] = guest.baseline()
        progress(result, "actual GNOME Software local package installation")
        result["graphical_install"] = guest.graphical_install()
        progress(result, "actual installed Sector/report/Project/eight-Cell functional smoke")
        result["functional_smoke"] = guest.functional_smoke()
        result["result"] = "GNOME_FUNCTIONAL_SMOKE_READY"
    except Exception as error:
        result["result"] = "FAIL"
        result["failure"] = str(error)
    finally:
        result["preparation_observations"] = getattr(guest, "preparation_observations", None)
        result["kvm_at_launch"] = getattr(guest, "kvm_at_launch", None)
        result["boot_observation"] = guest.boot_observation()
        result["owned_guest_and_private_image_key_cleanup"] = guest.close()
        (OUTPUT / "fresh-gnome-baseline.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result))
    return 0 if result["result"] == "GNOME_FUNCTIONAL_SMOKE_READY" and result["owned_guest_and_private_image_key_cleanup"] else 1


if __name__ == "__main__":
    def interrupted(_signal, _frame):
        raise SystemExit("Owned guest preparation interrupted")
    signal.signal(signal.SIGTERM, interrupted)
    sys.exit(main())
