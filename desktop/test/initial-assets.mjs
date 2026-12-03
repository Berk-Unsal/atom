// Controlled native startup boundary; no protocol response or guard result is replaced.
import assert from "node:assert/strict";
import fs from "node:fs/promises";
import path from "node:path";
import os from "node:os";
import { createRequire } from "node:module";
import { launchNative } from "./native-launch.mjs";
import { sourceIdentity, processTree, assertExited, sleep } from "./qualification-support.mjs";
import { waitForRuntime } from "./runtime-wait.mjs";

const require = createRequire(import.meta.url);
const desktop = path.resolve(import.meta.dirname, ".."), root = path.dirname(desktop);
const output = path.join(desktop, "test-results/initial-assets.json");
const scratch = await fs.mkdtemp(path.join(os.tmpdir(), "atom-initial-routing-"));
const bootstrap = path.join(scratch, "bootstrap"), resources = path.join(scratch, "resources");
const probeURL = "app://atom/assets/atom-initial-policy-probe.js";
const result = { ...sourceIdentity(root), rf_posts: [],
  scope: "Controlled real Electron SDK: actual main/router/guard, real blank document and a test-side app navigation gate. One harmless private asset; no fabricated frame URL or policy result. Not a performance/installed-app acceptance run." };
let application;
try {
  result.resource_build_commit = JSON.parse(await fs.readFile(path.join(desktop, "build/resources/build-info.json"), "utf8")).commit;
  if (!result.source_dirty) assert.equal(result.resource_build_commit, result.source_commit, "Build resources for the committed native regression");
  await fs.mkdir(bootstrap); await fs.mkdir(resources);
  for (const name of ["atom-api", "data-pipeline", "atom.png", "build-info.json"]) {
    await fs.symlink(path.join(desktop, "build/resources", name), path.join(resources, name));
  }
  await fs.cp(path.join(desktop, "build/resources/dist"), path.join(resources, "dist"), { recursive: true, dereference: true });
  await fs.writeFile(path.join(resources, "dist/assets/atom-initial-policy-probe.js"), "globalThis.__atomInitialPolicyProbe=true;\n");
  await fs.writeFile(path.join(bootstrap, "package.json"), JSON.stringify({ main: "main.cjs" }));
  await fs.writeFile(path.join(bootstrap, "main.cjs"), `
    const { BrowserWindow } = require("electron");
    const policy = require(${JSON.stringify(path.join(desktop, "lib/policy.cjs"))});
    const original = policy.allowRendererRequest;
    globalThis.__initialProbeGuard = [];
    globalThis.__initialProbeObservationFailure = false;
    policy.allowRendererRequest = function(details, contents, dev, pending) {
      const allowed = original(details, contents, dev, pending);
      if (details.url === ${JSON.stringify(probeURL)} && globalThis.__initialProbeGuard.length < 10) {
        try {
          globalThis.__initialProbeGuard.push({ allowed, pending: pending === true,
            owned: Boolean(contents && details.webContentsId === contents.id),
            frame_present: Boolean(details.frame),
            same_frame: Boolean(details.frame && details.frame === contents?.mainFrame),
            document_uncommitted: Boolean(contents && ["", "about:blank"].includes(contents.getURL())),
            frame_uncommitted: Boolean(details.frame && ["", "about:blank"].includes(details.frame.url)) });
        } catch { globalThis.__initialProbeObservationFailure = true; }
      }
      return allowed;
    };
    const load = BrowserWindow.prototype.loadURL;
    BrowserWindow.prototype.loadURL = function(url, ...args) {
      if (url !== "app://atom/") return load.call(this, url, ...args);
      const owner = this;
      // Initialize a real renderer, then hold only the initial app navigation.
      return load.call(owner, "about:blank").then(() => new Promise((resolve, reject) => {
        globalThis.__releaseInitialProbe = () => load.call(owner, url, ...args).then(resolve, reject);
      }));
    };
    require(${JSON.stringify(path.join(desktop, "main.cjs"))});
  `);
  const env = { ...process.env, ATOM_DESKTOP_TEST_PROFILE: path.join(scratch, "profile"), ATOM_DESKTOP_TEST_RESOURCES: resources };
  delete env.ELECTRON_RUN_AS_NODE; delete env.ATOM_DESKTOP_DEV_SERVER; delete env.ATOM_DESKTOP_DEV_CONTROL;
  application = await launchNative({ executablePath: require("electron"), args: [bootstrap], env, chromiumSandbox: true, timeout: 60_000 });
  result.electron = await application.evaluate(() => process.versions.electron);
  assert.equal(result.electron, JSON.parse(await fs.readFile(path.join(desktop, "package.json"), "utf8")).devDependencies.electron);
  const page = await application.firstWindow();
  page.on("request", (request) => {
    if (request.method() === "POST" && request.url().startsWith("app://atom/api/")) result.rf_posts.push(new URL(request.url()).pathname);
  });
  const deadline = Date.now() + 10_000;
  while (!await application.evaluate(() => Boolean(globalThis.__releaseInitialProbe)) && Date.now() < deadline) await sleep(25);
  assert.equal(await application.evaluate(() => Boolean(globalThis.__releaseInitialProbe)), true);
  result.native = await application.evaluate(({ BrowserWindow }) => {
    const contents = BrowserWindow.getAllWindows()[0].webContents;
    return { document_uncommitted: ["", "about:blank"].includes(contents.getURL()),
      frame_uncommitted: ["", "about:blank"].includes(contents.mainFrame.url), sandboxed: contents.getLastWebPreferences().sandbox };
  });
  assert.deepEqual(result.native, { document_uncommitted: true, frame_uncommitted: true, sandboxed: true });
  result.capability = await page.evaluate(async () => {
    if (!window.atomDesktop) return "bridge-absent";
    try { await window.atomDesktop.getInfo(); return "unexpected-authority"; } catch { return "rejected"; }
  });
  assert.ok(["bridge-absent", "rejected"].includes(result.capability));
  result.renderer = await page.evaluate(() => ({ node: typeof window.require, process: typeof window.process }));
  assert.deepEqual(result.renderer, { node: "undefined", process: "undefined" });
  result.asset = await page.evaluate((url) => new Promise((resolve) => {
    let done = false;
    const finish = (outcome) => {
      if (done) return; done = true; clearTimeout(timer); resolve({ outcome, marker: globalThis.__atomInitialPolicyProbe === true });
    };
    const timer = setTimeout(() => finish("timeout"), 10_000), script = document.createElement("script");
    script.onload = () => finish("loaded"); script.onerror = () => finish("error");
    script.src = url; document.head.append(script);
  }), probeURL);
  result.guard = await application.evaluate(() => globalThis.__initialProbeGuard);
  assert.deepEqual(result.asset, { outcome: "loaded", marker: true });
  assert.deepEqual(result.guard, [{ allowed: true, pending: true, owned: true, frame_present: true,
    same_frame: true, document_uncommitted: true, frame_uncommitted: true }]);
  await application.evaluate(() => { void globalThis.__releaseInitialProbe(); });
  await page.getByRole("button", { name: "Run Sector", exact: true }).waitFor({ timeout: 60_000 });
  await waitForRuntime(page, (state) => state.state === "ready");
  const info = await page.evaluate(() => window.atomDesktop.getInfo());
  assert.equal(info.commit, result.resource_build_commit); assert.equal(info.rendererSandboxed, true);
  result.committed_app_usable = true;
  // Use the same existing file: an absent-file error cannot satisfy Worker denial.
  result.worker = await page.evaluate((url) => new Promise((resolve) => {
    let worker, done = false;
    const finish = (outcome) => {
      if (done) return; done = true; clearTimeout(timer); worker?.terminate(); resolve({ outcome });
    };
    const timer = setTimeout(() => finish("timeout"), 10_000);
    try {
      worker = new Worker(url); worker.onerror = (event) => { event.preventDefault(); finish("error"); };
      worker.onmessage = () => finish("unexpected-message");
    } catch { finish("constructor-error"); }
  }), probeURL);
  result.guard = await application.evaluate(() => globalThis.__initialProbeGuard);
  assert.equal(await application.evaluate(() => globalThis.__initialProbeObservationFailure), false);
  assert.equal(result.guard.length, 2);
  assert.deepEqual(result.guard[1], { allowed: false, pending: false, owned: false, frame_present: false,
    same_frame: false, document_uncommitted: false, frame_uncommitted: false });
  assert.deepEqual(result.worker, { outcome: "error" });
  result.initial_navigation_cleared = true;
  assert.deepEqual(result.rf_posts, []); result.result = "PASS";
} catch (error) { result.result = "FAIL"; result.failure = error.message; process.exitCode = 1; }
finally {
  if (application) {
    const owned = await processTree(application.process().pid);
    if (result.result !== "PASS") await application.evaluate(({ app }) => app.exit()).catch(() => {});
    await application.close(); await assertExited(owned.processes.map((row) => row.pid));
    result.owned_cleanup = true;
  }
  await fs.rm(scratch, { recursive: true, force: true });
  await fs.mkdir(path.dirname(output), { recursive: true });
  await fs.writeFile(output, JSON.stringify(result, null, 2) + "\n");
  console.log(JSON.stringify(result, null, 2));
}
