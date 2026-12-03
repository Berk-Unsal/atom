// Host-run checks against the actual graphically installed guest executable.
import assert from "node:assert/strict";
import fs from "node:fs/promises";
import path from "node:path";
import { guestTransport } from "./fresh-gnome-transport.mjs";
import { waitForRuntime } from "./runtime-wait.mjs";
import { sourceIdentity, sleep, sha256 } from "./qualification-support.mjs";
import { freshDatasets } from "./fresh-gnome-datasets.mjs";
import { freshNativeFiles } from "./fresh-gnome-native-files.mjs";
import { packagedNetworkSmoke } from "./packaged-network.mjs";
import { exportProjectFile } from "../../frontend-react/src/utils/projectStore.js";
import nativePaths from "../lib/native-paths.cjs";

assert.equal(process.argv.length, 4, "Usage: fresh-gnome-smoke.mjs PRIVATE_CONTROL PRIVATE_SHARE");
const [control, scratch] = process.argv.slice(2), root = path.resolve(import.meta.dirname, "../..");
const transport = await guestTransport(control);
assert.equal(await fs.realpath(scratch), path.join(path.dirname(path.dirname(control)), "share"));
const identity = sourceIdentity(root);
const result = { source_commit: identity.source_commit, source_dirty: identity.source_dirty, automation_host: identity.reference, scope: "Actual fresh GNOME-installed app: Sector, saved Version/report PDF/project, relaunch and full eight-Cell network functional smoke. The initial Project/PDF supporting case supplies chooser responses; separate native Project/PDF/Print-cancel/completed-local-print and full-layer dataset cases use actual OS controls. Other faults/parity/performance and full D11 acceptance remain separate.", result: "FAIL", rf_posts: [] };
result.guest_session = transport.session;
assert.equal(result.source_dirty, false);
const version = (await fs.readFile(path.join(root, "VERSION"), "utf8")).trim();
const expectedElectron = JSON.parse(await fs.readFile(path.join(root, "desktop/package.json"), "utf8")).devDependencies.electron;
const home = path.join(scratch, "Guest native home — çığ spaces"), file = path.join(scratch, "Türkçe guest.atom-project.json"), pdf = path.join(scratch, "Guest report — çığ.pdf");
await fs.mkdir(home, { mode: 0o700 });
const env = { ...process.env, HOME: home, PATH: "/usr/bin:/bin", XDG_DATA_HOME: path.join(home, "data"), XDG_CONFIG_HOME: path.join(home, "config"), XDG_CACHE_HOME: path.join(home, "cache"), XDG_STATE_HOME: path.join(home, "state"),
  ATOM_DESKTOP_TEST_PROFILE: path.join(scratch, "must-not-use"), ATOM_DESKTOP_TEST_RESOURCES: "/nonexistent", ATOM_DESKTOP_DEV_SERVER: "http://127.0.0.1:1" };
delete env.ELECTRON_RUN_AS_NODE;
const expected = nativePaths.nativePaths({ packaged: true, home, env });
let app, page, pids = [];
async function until(predicate, message) {
  const deadline = Date.now() + 30_000;
  while (Date.now() < deadline) { if (await predicate()) return; await sleep(50); }
  throw new Error(message);
}
async function activeProject() {
  return page.evaluate(() => new Promise((resolve, reject) => {
    const request = indexedDB.open("atom-planning-workspace", 1);
    request.onerror = () => reject(new Error("Guest project read failed"));
    request.onsuccess = () => {
      const database = request.result, read = database.transaction("workspace").objectStore("workspace").get("current");
      read.onsuccess = () => { const state = read.result; database.close(); resolve(state?.projects?.find((project) => project.id === state.activeProjectId)); };
      read.onerror = () => { database.close(); reject(new Error("Guest project transaction failed")); };
    };
  }));
}
async function launch() {
  app = await transport.launch({ cwd: home, args: [transport.ozoneArgument], env, chromiumSandbox: true, timeout: 60_000 });
  page = await app.firstWindow(); page.setDefaultTimeout(30_000);
  page.on("request", (request) => { if (request.method() === "POST" && request.url().startsWith("app://atom/api/")) result.rf_posts.push(new URL(request.url()).pathname); });
  await page.waitForURL("app://atom/"); await page.getByRole("button", { name: "Run Sector", exact: true }).waitFor();
  await waitForRuntime(page, (runtime) => runtime.state === "ready");
  const info = await page.evaluate(() => window.atomDesktop.getInfo());
  assert.equal(info.commit, result.source_commit); assert.equal(info.rendererSandboxed, true);
  assert.deepEqual(await app.evaluate(({ app }) => ({ packaged: app.isPackaged, version: app.getVersion(), profile: app.getPath("userData") })), { packaged: true, version, profile: expected.profile });
  const engine = await app.evaluate(() => ({ electron: process.versions.electron, chromium: process.versions.chrome, embedded_node: process.versions.node }));
  assert.equal(engine.electron, expectedElectron);
  result.guest_engine = engine;
  const tree = await transport.processTree(app.process().pid); pids = tree.processes.map((row) => row.pid);
  assert.equal(tree.processes.filter((row) => row.executable === "atom-api").length, 1);
  result.guest_processes = tree.processes;
  assert.equal(await fs.stat(env.ATOM_DESKTOP_TEST_PROFILE).then(() => true, () => false), false);
}
async function quit() {
  const tree = await transport.processTree(app.process().pid); pids = [...new Set([...pids, ...tree.processes.map((row) => row.pid)])];
  await app.evaluate(({ app }) => app.quit());
  let timer;
  try { await Promise.race([app.close(), new Promise((_, reject) => { timer = setTimeout(() => reject(new Error("Guest ordinary Quit exceeded 15 seconds")), 15_000); })]); }
  finally { clearTimeout(timer); }
  app = null; await transport.assertExited(pids); pids = [];
}
try {
  result.phase = "Sector";
  await launch();
  const [sector] = await Promise.all([page.waitForResponse((response) => response.url() === "app://atom/api/analyze-sector" && response.request().method() === "POST", { timeout: 90_000 }), page.getByRole("button", { name: "Run Sector", exact: true }).click()]);
  assert.equal(sector.status(), 200);
  await page.locator(".run-state").filter({ hasText: /^Ready$/ }).waitFor({ timeout: 120_000 });
  await page.getByRole("button", { name: /^Project menu,/ }).click(); await page.getByRole("button", { name: "Save Version", exact: true }).click();
  await page.getByText("Version saved", { exact: true }).waitFor(); await page.keyboard.press("Escape");
  result.phase = "report PDF";
  await page.getByRole("button", { name: "Review workspace", exact: true }).click(); await page.locator("#stage-tool-review-report").click();
  await page.locator(".report-source-lineage").filter({ hasText: "Runs: Simulation Run" }).first().waitFor();
  await app.evaluate(({ dialog }, file) => { dialog.showSaveDialog = async () => ({ canceled: false, filePath: file }); }, pdf);
  await page.getByRole("button", { name: "Save PDF", exact: true }).click();
  await until(async () => (await fs.stat(pdf).catch(() => null))?.size > 0, "Guest PDF was not saved");
  await until(() => page.getByRole("button", { name: "Save PDF", exact: true }).isEnabled(), "Guest PDF export did not finish");
  const report = await fs.readFile(pdf); assert.equal(report.subarray(0, 5).toString(), "%PDF-"); result.pdf = { bytes: report.length, sha256: sha256(report) };
  result.phase = "Project Save and relaunch";
  await app.evaluate(({ Menu, dialog }, file) => { dialog.showSaveDialog = async () => ({ canceled: false, filePath: file }); Menu.getApplicationMenu().getMenuItemById("atom-project-save-as").click(); }, file);
  const clean = async () => (await page.evaluate(async () => (await window.atomDesktop.getProjectFileState()).value)).some((state) => state.path === file && !state.dirty);
  await until(clean, "Guest Project Save did not establish a clean association");
  const saved = await fs.readFile(file); result.project = { bytes: saved.length, sha256: sha256(saved) };
  assert.equal(JSON.parse(saved).schemaVersion, 3); await quit(); await launch(); await until(clean, "Guest association was not restored");
  assert.deepEqual(JSON.parse(exportProjectFile(await activeProject())), JSON.parse(saved)); assert.equal(sha256(await fs.readFile(file)), result.project.sha256);
  await quit(); assert.deepEqual(result.rf_posts, ["/api/analyze-sector"]);
  result.network = {}; result.phase = "eight-Cell network";
  await packagedNetworkSmoke({ executable: "/opt/atom-planner/atom-desktop", scratch, sourceCommit: result.source_commit, version, installedSession: transport.session, evidence: result.network,
    launchApplication: transport.launch, observeProcesses: transport.processTree, verifyExited: transport.assertExited });
  assert.equal(sha256(await fs.readFile(file)), result.project.sha256);
  result.native_files = {}; result.phase = "actual native file portals";
  await freshNativeFiles({ transport, scratch, sourceCommit: result.source_commit, version, evidence: result.native_files });
  result.datasets = {}; result.phase = "actual native full-pack dataset import and activation";
  await freshDatasets({ transport, scratch, sourceCommit: result.source_commit, version, evidence: result.datasets });
  result.result = "PASS";
} catch (error) {
  result.failure = error.message;
  await page?.screenshot({ path: path.join(root, "desktop/test-results/fresh-gnome-smoke-failure.png"), timeout: 5000 }).catch(() => {});
  throw error;
} finally {
  await fs.writeFile(path.join(root, "desktop/test-results/fresh-gnome-smoke.json"), JSON.stringify(result, null, 2) + "\n");
  if (app) { await app.evaluate(({ app }) => app.exit()).catch(() => {}); await app.close().catch(() => {}); if (pids.length) await transport.assertExited(pids); }
}
