// Fresh guest native portal case. No Electron dialog response is supplied.
import assert from "node:assert/strict";
import fs from "node:fs/promises";
import path from "node:path";
import { execFileSync } from "node:child_process";
import { waitForRuntime } from "./runtime-wait.mjs";
import { sleep, sha256 } from "./qualification-support.mjs";
import { exportProjectFile } from "../../frontend-react/src/utils/projectStore.js";
import { observeNativePrint, probeHiddenReport } from "./fresh-gnome-print-observation.mjs";

export async function freshNativeFiles({ transport, scratch, sourceCommit, version, evidence }) {
  const root = path.join(scratch, "native-surfaces"), home = path.join(root, "Native home — çığ spaces"), documents = path.join(root, "Documents — çığ");
  await fs.mkdir(root, { mode: 0o700 }); await fs.mkdir(home, { mode: 0o700 }); await fs.mkdir(documents, { mode: 0o700 });
  const file = path.join(documents, "Çankaya Ağ Planı — çığ.atom-project.json"), copy = path.join(documents, "Imported copy — çığ.atom-project.json"), pdf = path.join(documents, "Türkçe report — çığ.pdf");
  const env = { ...process.env, HOME: home, PATH: "/usr/bin:/bin", XDG_DATA_HOME: path.join(home, "data"), XDG_CONFIG_HOME: path.join(home, "config"), XDG_CACHE_HOME: path.join(home, "cache"), XDG_STATE_HOME: path.join(home, "state") };
  delete env.ELECTRON_RUN_AS_NODE;
  Object.assign(evidence, { result: "FAIL", scope: "Actual fresh GNOME-installed app and real GTK/GNOME file portal; Project Open/Save/cancellation, Unicode Save PDF, actual Print cancellation and completed local virtual-printer report output. No supplied chooser or Print response. Physical paper and full D11 acceptance remain separate.", dialogs: [], rf_posts: [] });
  let app, page, owned = [], nativePID;
  async function until(predicate, message, timeout = 30_000) {
    const deadline = Date.now() + timeout;
    while (Date.now() < deadline) { if (await predicate()) return; await sleep(50); }
    throw new Error(message);
  }
  const command = (id) => app.evaluate(({ Menu }, id) => Menu.getApplicationMenu().getMenuItemById(id).click(), id);
  async function drive(operation, title, target) {
    const receipt = await transport.fileDialog({ operation, title, target, root });
    assert.equal(receipt.native_widgets_only, true); evidence.dialogs.push(receipt);
  }
  async function verifyPrintOutcome(index, canceled) {
    const rows = await app.evaluate(() => globalThis.__atomFreshPrintObservations || []);
    evidence.print_observations = rows;
    assert.equal(rows.length, index + 1);
    const row = rows[index];
    assert.ok(row.output_invoked && row.surface_requested && row.surface_loaded && row.shown && row.closed && row.invoked && row.print_observer_installed && row.output_resolved);
    assert.equal(row.calls, 1); assert.equal(row.callbacks, 1);
    assert.equal(row.success, !canceled); assert.equal(row.canceled, canceled); assert.equal(row.printed, !canceled);
    if (canceled) assert.equal(row.reason, "Print job canceled");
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
  const artifacts = () => page.evaluate(() => new Promise((resolve, reject) => {
    const request = indexedDB.open("atom-artifacts", 1);
    request.onupgradeneeded = () => request.transaction.abort(); request.onerror = () => reject(new Error("Guest artifact store unavailable"));
    request.onsuccess = () => {
      const database = request.result, read = database.transaction("metadata").objectStore("metadata").getAll();
      read.onsuccess = () => { database.close(); resolve(read.result.map((row) => ({ id: row.metadata.artifact_id, hash: row.metadata.content_hash }))); };
      read.onerror = () => { database.close(); reject(new Error("Guest artifact metadata unavailable")); };
    };
  }));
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
    app = await transport.launch({ cwd: home, args: [transport.ozoneArgument], env, chromiumSandbox: true, timeout: 60_000 });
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
    const savedText = execFileSync("pdftotext", [pdf, "-"], { encoding: "utf8", timeout: 10_000 });
    assert.ok(savedText.includes("Çankaya Ağ Planı") && savedText.includes("Simulation Run"));
    evidence.saved_pdf_unicode_text_preserved = true;
    evidence.phase = "actual native Print cancellation";
    evidence.print_observer = await app.evaluate(observeNativePrint);
    const appPID = await app.evaluate(() => process.pid);
    nativePID = appPID;
    evidence.native_environment = await transport.nativeEnvironment(appPID);
    evidence.printers = await app.evaluate(async ({ BrowserWindow }) => (await BrowserWindow.getAllWindows()[0].webContents.getPrintersAsync()).map((printer) => ({ name: printer.name, status: printer.status })));
    assert.ok(evidence.printers.some((printer) => printer.name === "AtomQualification"));
    const beforePrint = await transport.printerState();
    const retainedArtifacts = await artifacts(); assert.ok(retainedArtifacts.length > 0);
    assert.equal(beforePrint.default, "system default destination: AtomQualification");
    assert.deepEqual(beforePrint.all_jobs, []); assert.equal(beforePrint.pdf_count, 0);
    await page.getByRole("button", { name: "Print", exact: true }).click();
    evidence.print_cancel = await transport.printAction(appPID, "cancel");
    await until(() => page.getByRole("button", { name: "Print", exact: true }).isEnabled(), "Actual Print cancellation did not return");
    await verifyPrintOutcome(0, true);
    assert.equal(sha256(await fs.readFile(pdf)), evidence.pdf.sha256);
    assert.deepEqual(await transport.printerState(), beforePrint); evidence.print_cancel_preserved_saved_pdf_and_queue = true;
    let retainedAfterPrint = await artifacts();
    for (const artifact of retainedArtifacts) assert.ok(retainedAfterPrint.some((row) => row.id === artifact.id && row.hash === artifact.hash));
    evidence.phase = "actual native Print submission and local output";
    await page.getByRole("button", { name: "Print", exact: true }).click();
    evidence.print_submit = await transport.printAction(appPID, "print");
    await until(() => page.getByRole("button", { name: "Print", exact: true }).isEnabled(), "Actual Print submission did not return");
    await verifyPrintOutcome(1, false);
    await until(async () => { const state = await transport.printerState(); return state.completed_jobs.length === 1 && state.pdf_count === 1; }, "Actual local CUPS printer did not complete one report", 60_000);
    const printed = path.join(root, "printed-report.pdf"), state = await transport.printerState(printed);
    assert.equal(state.all_jobs.length, 1); assert.equal(state.completed_jobs.length, 1);
    const bytes = await fs.readFile(printed); assert.equal(sha256(bytes), state.pdf.sha256);
    evidence.completed_print_job = { ...state.pdf, queue: "AtomQualification", completed_jobs: state.completed_jobs.length };
    const raster = path.join(root, "printed-report");
    execFileSync("pdftoppm", ["-f", "1", "-singlefile", "-scale-to-x", "1400", "-scale-to-y", "-1", "-png", printed, raster], { timeout: 20_000 });
    const visualText = execFileSync("tesseract", [raster + ".png", "stdout", "--psm", "3"], { encoding: "utf8", timeout: 20_000 });
    const folded = visualText.normalize("NFKD").replace(/\p{M}/gu, "").replaceAll("ı", "i").toLowerCase().replace(/\s+/g, " ");
    evidence.printed_visual = { characters: visualText.length, sha256: sha256(visualText), project_label_recovered: folded.includes("cankaya ag plani"), run_label_recovered: folded.includes("simulation run"), report_title_recovered: folded.includes("planning report") };
    assert.ok(evidence.printed_visual.project_label_recovered && evidence.printed_visual.run_label_recovered && evidence.printed_visual.report_title_recovered);
    assert.equal(sha256(await fs.readFile(pdf)), evidence.pdf.sha256);
    retainedAfterPrint = await artifacts();
    for (const artifact of retainedArtifacts) assert.ok(retainedAfterPrint.some((row) => row.id === artifact.id && row.hash === artifact.hash));
    evidence.native_print_actions_preserved_retained_artifacts = true;
    evidence.print_observations = await app.evaluate(() => globalThis.__atomFreshPrintObservations || []);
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
    if (app) evidence.print_observations = await app.evaluate(() => globalThis.__atomFreshPrintObservations || []).catch(() => []);
    if (nativePID) evidence.native_environment_after_print_failure = await transport.nativeEnvironment(nativePID).catch(() => ({ unavailable: true }));
    evidence.failure_frame = await transport.captureFailureFrame().catch(() => ({ captured: false }));
    if (app && evidence.print_observations?.some((row) => row.surface_rejected && row.reason === "Report surface did not load")) {
      evidence.hidden_report_probe = await app.evaluate(probeHiddenReport).catch(() => ({ supporting_only: true, unavailable: true }));
    }
    throw error;
  } finally {
    if (app) { await app.evaluate(({ app }) => app.exit()).catch(() => {}); await app.close().catch(() => {}); if (owned.length) await transport.assertExited(owned); }
  }
}
