// Observe the real production request predicate without changing its decision.
// This isolates the runtime's custom-scheme Worker interception contract.
import assert from "node:assert/strict";
import fs from "node:fs/promises";
import os from "node:os";
import path from "node:path";
import { createRequire } from "node:module";
import { launchNative } from "./native-launch.mjs";
import { sourceIdentity, processTree, assertExited } from "./qualification-support.mjs";

const require = createRequire(import.meta.url), desktop = path.resolve(import.meta.dirname, ".."), root = path.dirname(desktop);
const scratch = await fs.mkdtemp(path.join(os.tmpdir(), "atom-worker-routing-"));
const bootstrap = path.join(scratch, "bootstrap"), probeURL = "app://atom/assets/atom-worker-policy-probe.js";
const result = { ...sourceIdentity(root), scope: "Actual production request predicate and sandboxed app, with a test-side delegating observer; no policy decision, protocol response, filesystem or RF method is replaced.", probe_url: probeURL };
let application, page;
try {
  result.resource_build_commit = JSON.parse(await fs.readFile(path.join(desktop, "build/resources/build-info.json"), "utf8")).commit;
  if (!result.source_dirty) assert.equal(result.resource_build_commit, result.source_commit, "Build resources for the committed qualification source");
  await fs.mkdir(bootstrap); await fs.writeFile(path.join(bootstrap, "package.json"), JSON.stringify({ main: "main.cjs" }));
  await fs.writeFile(path.join(bootstrap, "main.cjs"), `
    const policy = require(${JSON.stringify(path.join(desktop, "lib/policy.cjs"))});
    const original = policy.allowRendererRequest;
    globalThis.__atomWorkerGuard = [];
    policy.allowRendererRequest = function(details, contents, devServer, initialDocumentPending) {
      const allowed = original(details, contents, devServer, initialDocumentPending);
      if (details.url === ${JSON.stringify(probeURL)} && globalThis.__atomWorkerGuard.length < 10) {
        globalThis.__atomWorkerGuard.push({ allowed, frame_present: Boolean(details.frame),
          owned_contents: Boolean(contents && details.webContentsId === contents.id), resource_type: details.resourceType });
      }
      return allowed;
    };
    require(${JSON.stringify(path.join(desktop, "main.cjs"))});
  `);
  const env = { ...process.env, ATOM_DESKTOP_TEST_PROFILE: path.join(scratch, "profile"), ATOM_DESKTOP_TEST_RESOURCES: path.join(desktop, "build/resources") };
  delete env.ELECTRON_RUN_AS_NODE; delete env.ATOM_DESKTOP_DEV_SERVER; delete env.ATOM_DESKTOP_DEV_CONTROL;
  application = await launchNative({ executablePath: require("electron"), args: [bootstrap], env, chromiumSandbox: true, timeout: 60_000 });
  page = await application.firstWindow(); await page.waitForURL("app://atom/"); await page.waitForLoadState("domcontentloaded");
  await page.getByRole("button", { name: "Run Sector", exact: true }).waitFor({ timeout: 60_000 });
  result.electron = await application.evaluate(() => process.versions.electron);
  assert.equal(result.electron, JSON.parse(await fs.readFile(path.join(desktop, "package.json"), "utf8")).devDependencies.electron);
  result.renderer = await page.evaluate(async () => ({ node: typeof window.require, process: typeof window.process, sandboxed: (await window.atomDesktop.getInfo()).rendererSandboxed }));
  assert.deepEqual(result.renderer, { node: "undefined", process: "undefined", sandboxed: true });
  result.worker = await page.evaluate((url) => new Promise((resolve) => {
    let worker, settled = false;
    const finish = (kind) => { if (settled) return; settled = true; clearTimeout(timer); worker?.terminate(); resolve({ outcome: kind }); };
    const timer = setTimeout(() => finish("timeout"), 10_000);
    try { worker = new Worker(url); worker.onerror = (event) => { event.preventDefault(); finish("error"); }; worker.onmessage = () => finish("unexpected-message"); }
    catch { finish("constructor-error"); }
  }), probeURL);
  result.guard = await application.evaluate(() => globalThis.__atomWorkerGuard);
  assert.ok(result.guard.length > 0, "Custom-scheme Worker main-script request must reach the actual production request predicate");
  assert.ok(result.guard.every((row) => row.allowed === false), "An unassociated Worker must not bypass the owned-frame request boundary");
  assert.deepEqual(result.worker, { outcome: "error" });
  const hostLog = await fs.readFile(path.join(scratch, "profile/native-state/logs/host.log"), "utf8");
  result.host_denial = hostLog.trim().split("\n").map(JSON.parse).find((row) => row.event === "renderer-request-blocked" && row.resource_type === "script" && row.owned_contents === false && row.frame_present === false);
  assert.ok(result.host_denial, "Production denial diagnostics must retain the frameless Worker ownership facts");
  result.result = "PASS";
} catch (error) { result.result = "FAIL"; result.failure = error.message; throw error; }
finally {
  if (application) {
    const owned = await processTree(application.process().pid);
    await application.close(); await assertExited(owned.processes.map((row) => row.pid));
    result.owned_process_cleanup = true;
  }
  await fs.rm(scratch, { recursive: true, force: true });
  await fs.mkdir(path.join(desktop, "test-results"), { recursive: true });
  await fs.writeFile(path.join(desktop, "test-results/worker-routing.json"), JSON.stringify(result, null, 2) + "\n");
  console.log(JSON.stringify(result, null, 2));
}
