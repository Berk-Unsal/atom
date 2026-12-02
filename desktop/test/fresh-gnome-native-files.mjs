// Fresh guest native portal case. No Electron dialog response is supplied.
import assert from "node:assert/strict";
import fs from "node:fs/promises";
import path from "node:path";
import { waitForRuntime } from "./runtime-wait.mjs";
import { sleep, sha256 } from "./qualification-support.mjs";
import { exportProjectFile } from "../../frontend-react/src/utils/projectStore.js";

export async function freshNativeFiles({ transport, scratch, sourceCommit, version, evidence }) {
  const root = path.join(scratch, "native-surfaces"), home = path.join(root, "Native home — çığ spaces"), documents = path.join(root, "Documents — çığ");
  await fs.mkdir(root, { mode: 0o700 }); await fs.mkdir(home, { mode: 0o700 }); await fs.mkdir(documents, { mode: 0o700 });
  const file = path.join(documents, "Çankaya Ağ Planı — çığ.atom-project.json"), copy = path.join(documents, "Imported copy — çığ.atom-project.json"), pdf = path.join(documents, "Türkçe report — çığ.pdf");
  const env = { ...process.env, HOME: home, PATH: "/usr/bin:/bin", XDG_DATA_HOME: path.join(home, "data"), XDG_CONFIG_HOME: path.join(home, "config"), XDG_CACHE_HOME: path.join(home, "cache"), XDG_STATE_HOME: path.join(home, "state") };
  delete env.ELECTRON_RUN_AS_NODE;
  Object.assign(evidence, { result: "FAIL", scope: "Actual fresh GNOME-installed app and real GTK/GNOME file portal; Project Open/Save/cancellation, report Save PDF and actual Print-dialog cancellation. No supplied chooser response. Submitted Print jobs and dataset/fault/performance coverage remain separately required.", dialogs: [], rf_posts: [] });
  let app, page, owned = [];
  async function until(predicate, message) {
    const deadline = Date.now() + 30_000;
    while (Date.now() < deadline) { if (await predicate()) return; await sleep(50); }
    throw new Error(message);
  }
  const command = (id) => app.evaluate(({ Menu }, id) => Menu.getApplicationMenu().getMenuItemById(id).click(), id);
  async function drive(operation, title, target) {
    const receipt = await transport.fileDialog({ operation, title, target, root });
    assert.equal(receipt.native_widgets_only, true); evidence.dialogs.push(receipt);
  }
  async function activeProject() {
    return page.evaluate(() => new Promise((resolve, reject) => {
      const request = indexedDB.open("atom-planning-workspace", 1);
      request.onerror = () => reject(new Error("Fresh native Project store unavailable"));
      request.onsuccess = () => {
        const database = request.result, read = database.transaction("workspace").objectStore("workspace").get("current");
        read.onsuccess = () => { const state = read.result; database.close(); resolve(state.projects.find((project) => project.id === state.activeProjectId)); };
        read.onerror = () => { database.close(); reject(new Error("Fresh native Project read failed")); };
      };
    }));
  }
  const states = () => page.evaluate(async () => (await window.atomDesktop.getProjectFileState()).value);
  async function clean(target) {
    const project = await activeProject();
    return (await states()).some((state) => state.id === project.id && state.path === target && !state.dirty);
  }
  async function settledDialog() {
    await until(() => page.getByRole("button", { name: "Save As", exact: true }).isEnabled(), "Native Project chooser did not settle");
    await page.keyboard.press("Escape");
  }
  try {
    evidence.phase = "launch";
    app = await transport.launch({ cwd: home, args: ["--ozone-platform=wayland"], env, chromiumSandbox: true, timeout: 60_000 });
    page = await app.firstWindow(); page.setDefaultTimeout(30_000);
    page.on("request", (request) => { if (request.method() === "POST" && request.url().startsWith("app://atom/api/")) evidence.rf_posts.push(new URL(request.url()).pathname); });
    await page.waitForURL("app://atom/"); await page.getByRole("button", { name: "Run Sector", exact: true }).waitFor();
    await waitForRuntime(page, (runtime) => runtime.state === "ready");
    const info = await page.evaluate(() => window.atomDesktop.getInfo());
    assert.equal(info.commit, sourceCommit); assert.equal(info.rendererSandboxed, true);
    assert.deepEqual(await app.evaluate(({ app }) => ({ packaged: app.isPackaged, version: app.getVersion() })), { packaged: true, version });
    await page.getByRole("button", { name: /^Project menu,/ }).click();
    await until(() => page.getByRole("button", { name: "Save As", exact: true }).isEnabled(), "Fresh working plan did not restore");
    await page.getByRole("textbox", { name: "Project name", exact: true }).fill("Çankaya Ağ Planı — çığ");
    await page.getByRole("button", { name: "Save project name", exact: true }).click(); await page.keyboard.press("Escape");
    evidence.phase = "actual native Save";
    await command("atom-project-save-as"); await drive("save", "Save A.T.O.M project", file); await settledDialog();
    await until(() => clean(file), "Real native Save did not establish a clean association");
    const saved = await fs.readFile(file), original = await activeProject();
    assert.equal(JSON.parse(saved).schemaVersion, 3); assert.equal(exportProjectFile(original), saved.toString());
    evidence.original_project = { bytes: saved.length, sha256: sha256(saved) };
    const before = await states(), canceled = path.join(documents, "Cancelled — must not exist.atom-project.json");
    evidence.phase = "actual native cancellation";
    await command("atom-project-save-as"); await drive("cancel", "Save A.T.O.M project", canceled); await settledDialog();
    await command("atom-project-open"); await drive("cancel", "Open A.T.O.M project", file); await settledDialog();
    assert.deepEqual(await states(), before); assert.equal(exportProjectFile(await activeProject()), exportProjectFile(original));
    assert.equal(await fs.stat(canceled).then(() => true, () => false), false); assert.equal(sha256(await fs.readFile(file)), sha256(saved));
    evidence.cancellation_preserved_project_bytes_and_association = true;
    evidence.phase = "actual native Open";
    await command("atom-project-open"); await drive("open", "Open A.T.O.M project", file); await settledDialog();
    await until(async () => (await activeProject()).id !== original.id, "Real Open did not create its independent editable copy");
    const imported = await activeProject();
    assert.deepEqual(imported.draft.plan, original.draft.plan); assert.equal(sha256(await fs.readFile(file)), sha256(saved));
    await command("atom-project-save-as"); await drive("save", "Save A.T.O.M project", copy); await settledDialog();
    await until(() => clean(copy), "Imported copy did not save to its separate destination");
    evidence.actual_open_preserved_inputs_and_original_bytes = true;
    evidence.phase = "Sector and real native Save PDF";
    const [sector] = await Promise.all([page.waitForResponse((response) => response.url() === "app://atom/api/analyze-sector" && response.request().method() === "POST", { timeout: 90_000 }), page.getByRole("button", { name: "Run Sector", exact: true }).click()]);
    assert.equal(sector.status(), 200); await page.locator(".run-state").filter({ hasText: /^Ready$/ }).waitFor({ timeout: 120_000 });
    await page.getByRole("button", { name: /^Project menu,/ }).click(); await page.getByRole("button", { name: "Save Version", exact: true }).click();
    await page.getByText("Version saved", { exact: true }).waitFor(); await page.keyboard.press("Escape");
    await page.getByRole("button", { name: "Review workspace", exact: true }).click(); await page.locator("#stage-tool-review-report").click();
    await page.locator(".report-source-lineage").filter({ hasText: "Runs: Simulation Run" }).first().waitFor();
    await page.getByRole("button", { name: "Save PDF", exact: true }).click(); await drive("save", "Save A.T.O.M report", pdf);
    await until(() => page.getByRole("button", { name: "Save PDF", exact: true }).isEnabled(), "Real PDF export did not finish");
    const report = await fs.readFile(pdf); assert.equal(report.subarray(0, 5).toString(), "%PDF-"); evidence.pdf = { bytes: report.length, sha256: sha256(report) };
    evidence.phase = "actual native Print cancellation";
    const appPID = await app.evaluate(() => process.pid);
    evidence.printers = await app.evaluate(async ({ BrowserWindow }) => (await BrowserWindow.getAllWindows()[0].webContents.getPrintersAsync()).map((printer) => ({ name: printer.name, status: printer.status })));
    await page.getByRole("button", { name: "Print", exact: true }).click();
    evidence.print_cancel = await transport.cancelPrint(appPID);
    await until(() => page.getByRole("button", { name: "Print", exact: true }).isEnabled(), "Actual Print cancellation did not return");
    assert.equal(sha256(await fs.readFile(pdf)), evidence.pdf.sha256);
    evidence.print_cancel_preserved_saved_pdf = true;
    await command("atom-project-save"); await settledDialog(); await until(() => clean(copy), "Final native Save did not finish clean");
    await until(async () => (await states()).filter((state) => state.path).every((state) => !state.dirty), "Associated files did not all finish hashing clean");
    assert.equal(sha256(await fs.readFile(file)), sha256(saved)); assert.deepEqual(evidence.rf_posts, ["/api/analyze-sector"]);
    evidence.phase = "ordinary Quit";
    const tree = await transport.processTree(app.process().pid); owned = tree.processes.map((row) => row.pid);
    assert.equal(tree.processes.filter((row) => row.executable === "atom-api").length, 1);
    await app.evaluate(({ app }) => app.quit());
    let timer;
    try { await Promise.race([app.close(), new Promise((_, reject) => { timer = setTimeout(() => reject(new Error("Fresh native Quit exceeded 15 seconds")), 15_000); })]); }
    finally { clearTimeout(timer); }
    app = null; await transport.assertExited(owned); evidence.ordinary_quit_and_owned_exit = true; evidence.result = "PASS";
  } catch (error) {
    evidence.failure = error.message;
    throw error;
  } finally {
    if (app) { await app.evaluate(({ app }) => app.exit()).catch(() => {}); await app.close().catch(() => {}); if (owned.length) await transport.assertExited(owned); }
  }
}
