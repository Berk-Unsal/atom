"use strict";
const assert = require("node:assert/strict");
const fs = require("node:fs/promises");
const path = require("node:path");
const { execFile } = require("node:child_process");
const { promisify } = require("node:util");
const run = promisify(execFile);

async function launchConfig({ workspace, executable, root, env, ownerPID }) {
  const stat = await fs.lstat(workspace);
  assert.ok(stat.isDirectory() && !stat.isSymbolicLink() && (stat.mode & 0o777) === 0o700 && stat.uid === process.getuid(), "Private owned lifecycle workspace required");
  workspace = await fs.realpath(workspace); root = await fs.realpath(root); executable = await fs.realpath(executable);
  assert.ok(path.basename(workspace).startsWith("atom-native-lifecycle-"), "Lifecycle workspace required");
  assert.equal(executable, path.join(root, "node_modules/electron/dist/Electron.app/Contents/MacOS/Electron"), "Only this checkout's Electron SDK may launch");
  assert.ok(Number.isSafeInteger(ownerPID) && ownerPID > 1, "Owned first instance required");
  assert.equal(await fs.realpath(env.ATOM_DESKTOP_TEST_RESOURCES), path.join(workspace, "resources"));
  const profile = await fs.lstat(env.ATOM_DESKTOP_TEST_PROFILE);
  assert.ok(profile.isDirectory() && !profile.isSymbolicLink() && (profile.mode & 0o777) === 0o700 && profile.uid === process.getuid(), "Private first-instance profile required");
  assert.equal(await fs.realpath(env.ATOM_DESKTOP_TEST_PROFILE), path.join(workspace, "profile"));
  assert.equal(env.ATOM_DESKTOP_DEV_SERVER, "http://127.0.0.1:5173");
  const environment = Object.fromEntries(Object.entries(env).filter(([key]) => ["PATH", "LANG", "LC_ALL", "TMPDIR"].includes(key)));
  Object.assign(environment, { ATOM_DESKTOP_TEST_PROFILE: env.ATOM_DESKTOP_TEST_PROFILE, ATOM_DESKTOP_TEST_RESOURCES: env.ATOM_DESKTOP_TEST_RESOURCES, ATOM_DESKTOP_DEV_SERVER: env.ATOM_DESKTOP_DEV_SERVER });
  return { workspace, executable, root, environment, ownerPID };
}

function launchResult(value, ownerPID) {
  assert.ok(Number.isSafeInteger(value.pid) && value.pid > 1 && value.pid !== ownerPID, "A distinct second instance must launch");
  assert.equal(value.executable_verified, true);
  assert.equal(value.second_instance_exited, true);
  return { method: "macos-nsworkspace", pid: value.pid, executable_verified: true, second_instance_exited: true };
}

async function launchSecondInstance(options) {
  assert.equal(process.platform, "darwin", "macOS system launch requires macOS");
  const config = await launchConfig(options);
  const input = path.join(config.workspace, "system-launch.json"), helper = path.join(config.workspace, "system-launch");
  await fs.writeFile(input, JSON.stringify(config), { mode: 0o600, flag: "wx" });
  await run("swiftc", [path.join(__dirname, "macos-system-launch.swift"), "-o", helper], { timeout: 60_000 });
  const { stdout } = await run(helper, [input], { timeout: 12_000 });
  return launchResult(JSON.parse(stdout), config.ownerPID);
}
module.exports = { launchConfig, launchResult, launchSecondInstance };
