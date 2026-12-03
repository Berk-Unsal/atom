"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs/promises");
const os = require("node:os");
const path = require("node:path");
const { launchConfig, launchResult } = require("./macos-system-launch.cjs");

test("macOS system-launch config keeps exact owned SDK/profile and a small environment", async () => {
  const workspace = await fs.mkdtemp(path.join(os.tmpdir(), "atom-native-lifecycle-"));
  try {
    await fs.chmod(workspace, 0o700);
    const root = path.join(workspace, "checkout", "desktop");
    const executable = path.join(root, "node_modules/electron/dist/Electron.app/Contents/MacOS/Electron");
    await fs.mkdir(path.dirname(executable), { recursive: true }); await fs.writeFile(executable, "fixture");
    const resources = path.join(workspace, "resources"); await fs.mkdir(resources);
    await fs.mkdir(path.join(workspace, "profile"), { mode: 0o700 });
    const env = { ATOM_DESKTOP_TEST_PROFILE: path.join(workspace, "profile"), ATOM_DESKTOP_TEST_RESOURCES: resources,
      ATOM_DESKTOP_DEV_SERVER: "http://127.0.0.1:5173", PATH: "/fixture/bin", PRIVATE_KEY: "private", ELECTRON_RUN_AS_NODE: "1" };
    const options = { workspace, executable, root, env, ownerPID: 123 };
    const result = await launchConfig(options);
    assert.equal(result.executable, await fs.realpath(executable));
    assert.deepEqual(Object.keys(result.environment).sort(), ["ATOM_DESKTOP_DEV_SERVER", "ATOM_DESKTOP_TEST_PROFILE", "ATOM_DESKTOP_TEST_RESOURCES", "PATH"]);
    for (const change of [
      { ownerPID: 1 }, { executable: path.join(workspace, "wrong") },
      { env: { ...env, ATOM_DESKTOP_TEST_PROFILE: path.dirname(workspace) } },
      { env: { ...env, ATOM_DESKTOP_TEST_RESOURCES: root } },
      { env: { ...env, ATOM_DESKTOP_DEV_SERVER: "https://untrusted.invalid" } },
    ]) await assert.rejects(launchConfig({ ...options, ...change }));
    await fs.chmod(workspace, 0o755); await assert.rejects(launchConfig(options));
    await fs.chmod(workspace, 0o700);
    const link = path.join(workspace, "atom-native-lifecycle-link"); await fs.symlink(workspace, link);
    await assert.rejects(launchConfig({ ...options, workspace: link }));
  } finally { await fs.rm(workspace, { recursive: true, force: true }); }
});

test("macOS launch receipt requires a distinct verified second process that exited", () => {
  const receipt = { pid: 456, executable_verified: true, second_instance_exited: true, private_extra: "excluded" };
  assert.deepEqual(launchResult(receipt, 123), { method: "macos-nsworkspace", pid: 456, executable_verified: true, second_instance_exited: true });
  for (const change of [{ pid: 123 }, { pid: 0 }, { pid: "456" }, { executable_verified: false }, { second_instance_exited: false }]) {
    assert.throws(() => launchResult({ ...receipt, ...change }, 123));
  }
});
