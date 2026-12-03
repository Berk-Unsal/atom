#!/usr/bin/env python3
"""Test-only feasibility probe, never a fresh GNOME/application acceptance."""

import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[2]


def command(*args):
    return subprocess.check_output(args, cwd=ROOT, text=True).strip()


def main():
    # No personal-machine device permission changes or guest execution here.
    # The surrounding workflow grants only its disposable runner user KVM access.
    if (os.environ.get("GITHUB_ACTIONS") != "true"
            or os.environ.get("RUNNER_ENVIRONMENT") != "github-hosted"
            or sys.platform != "linux" or platform.machine() != "x86_64"
            or os.getuid() == 0):
        raise SystemExit("Fresh GNOME host probe requires an ordinary user on a disposable hosted Linux x86_64 runner")
    release = dict(line.split("=", 1) for line in Path("/etc/os-release").read_text().splitlines() if "=" in line)
    if release.get("ID", "").strip('"') != "ubuntu" or release.get("VERSION_ID", "").strip('"') != "24.04":
        raise SystemExit("Ubuntu 24.04 host required")
    result = {
        "source_commit": command("git", "rev-parse", "HEAD"),
        "source_dirty": bool(command("git", "status", "--porcelain")),
        "scope": "Disposable runner KVM feasibility only: paused 128 MiB QEMU machine, no guest disk/OS/application. Does not qualify a fresh GNOME graphical installation, D11, performance or distribution.",
        "reference": {"kernel": platform.release(), "architecture": platform.machine(),
                      "logical_cpus": os.cpu_count(),
                      "memory_bytes": os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES")},
        "kvm_device_present": Path("/dev/kvm").is_char_device(),
        "kvm_device_accessible": os.access("/dev/kvm", os.R_OK | os.W_OK),
    }
    try:
        assert not result["source_dirty"], "Clean qualification source required"
        assert result["kvm_device_present"] and result["kvm_device_accessible"], "Usable KVM device unavailable"
        executable = shutil.which("qemu-system-x86_64")
        assert executable, "QEMU executable unavailable"
        result["qemu_version"] = command(executable, "--version").splitlines()[0]
        requests = [{"execute": "qmp_capabilities", "id": "capabilities"},
                    {"execute": "query-kvm", "id": "kvm"},
                    {"execute": "quit", "id": "quit"}]
        process = subprocess.run(
            [executable, "-name", "atom-fresh-gnome-host-probe", "-machine", "q35,accel=kvm",
             "-cpu", "host", "-m", "128M", "-nodefaults", "-display", "none", "-serial", "none",
             "-monitor", "none", "-S", "-qmp", "stdio"],
            input="".join(json.dumps(request) + "\n" for request in requests), text=True,
            capture_output=True, timeout=15, check=False)
        result["exit_code"] = process.returncode
        result["stderr"] = process.stderr[-1500:]
        replies = [json.loads(line) for line in process.stdout.splitlines() if line.strip()]
        result["kvm"] = next((reply.get("return") for reply in replies if reply.get("id") == "kvm"), None)
        assert process.returncode == 0 and not any("error" in reply for reply in replies), "QEMU initialization failed"
        assert result["kvm"] == {"enabled": True, "present": True}, "Hardware virtualization not enabled"
        result["owned_paused_process_exited"] = True
        result["result"] = "PASS"
    except Exception as error:
        result["result"] = "FAIL"
        result["failure"] = str(error)
    output = ROOT / "desktop/test-results/fresh-gnome-host.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result))
    return 0 if result["result"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
