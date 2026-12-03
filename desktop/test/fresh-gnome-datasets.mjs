// Actual fresh installed-app dataset UI and native manifest chooser. Full
// repository layer bytes remain unchanged; fixture IDs/names are explicit.
import assert from "node:assert/strict";
import fs from "node:fs/promises";
import path from "node:path";
import { waitForRuntime } from "./runtime-wait.mjs";
import { sha256, sleep } from "./qualification-support.mjs";
import { importProjectFile } from "../../frontend-react/src/utils/projectStore.js";

export async function freshDatasets({ transport, scratch, sourceCommit, version, evidence }) {
  const nativeRoot = path.join(scratch, "native-surfaces"), documents = path.join(nativeRoot, "Dataset documents — çığ"), home = path.join(nativeRoot, "Dataset home — çığ spaces");
  await fs.mkdir(documents, { mode: 0o700 }); await fs.mkdir(home, { mode: 0o700 });
  const repository = path.resolve(import.meta.dirname, "../.."), canonical = path.join(repository, "data-pipeline");
  const canonicalBytes = await fs.readFile(path.join(canonical, "manifest.json")), originalManifest = JSON.parse(canonicalBytes);
  const env = { ...process.env, HOME: home, PATH: "/usr/bin:/bin", XDG_DATA_HOME: path.join(home, "data"), XDG_CONFIG_HOME: path.join(home, "config"), XDG_CACHE_HOME: path.join(home, "cache"), XDG_STATE_HOME: path.join(home, "state") };
  delete env.ELECTRON_RUN_AS_NODE;
  Object.assign(evidence, { result: "FAIL", scope: "Actual graphically installed app, real native manifest chooser, full original layer bytes with explicit fixture IDs/names. Internal functional evidence only; data/provider/public-distribution approval and full D11 remain separate.", fixture_identity_only_changes: true,
    canonical_manifest_sha256: sha256(canonicalBytes), layer_sha256: originalManifest.sha256, dialogs: [], rf_posts: [] });
  let app, page, owned = [];
  async function until(predicate, message, timeout = 30_000) {
    const deadline = Date.now() + timeout;
    while (Date.now() < deadline) { if (await predicate()) return; await sleep(50); }
    throw new Error(message);
  }
  async function fixture(name, id) {
    const directory = path.join(documents, name); await fs.mkdir(directory, { mode: 0o700 });
    for (const layer of ["towers", "buildings"]) {
      const file = originalManifest.files[layer], source = path.join(canonical, file), target = path.join(directory, file);
      assert.equal(sha256(await fs.readFile(source)), originalManifest.sha256[originalManifest.files[layer]]);
      await fs.mkdir(path.dirname(target), { recursive: true, mode: 0o700 }); await fs.copyFile(source, target);
    }
    const manifest = { ...originalManifest, id, name: `Çankaya full-pack ${name}` };
    const bytes = JSON.stringify(manifest, null, 2) + "\n";
    await fs.writeFile(path.join(directory, "manifest.json"), bytes); await fs.writeFile(path.join(directory, "unrelated-private.txt"), "not a declared dataset file");
    return { directory, manifest, manifest_sha256: sha256(bytes) };
  }
  const registry = () => page.evaluate(async () => (await window.atomDesktop.getDatasetRegistry()).value);
  const dialog = () => page.getByRole("dialog", { name: "Dataset packs", exact: true });
  const command = (id) => app.evaluate(({ Menu }, id) => Menu.getApplicationMenu().getMenuItemById(id).click(), id);
  async function meta() {
    return page.evaluate(async () => {
      const runtime = await window.atomDesktop.getRuntime();
      const response = await fetch("/api/meta", { headers: { "x-atom-client": "1", "x-atom-runtime-generation": runtime.generation } });
      return response.ok ? response.json() : null;
    });
  }
  async function launch() {
    app = await transport.launch({ cwd: home, args: ["--ozone-platform=wayland"], env, chromiumSandbox: true, timeout: 60_000 });
    page = await app.firstWindow(); page.setDefaultTimeout(30_000);
    page.on("request", (request) => { if (request.method() === "POST" && request.url().startsWith("app://atom/api/") && !request.url().endsWith("/api/datasets/switch")) evidence.rf_posts.push(new URL(request.url()).pathname); });
    await page.waitForURL("app://atom/"); await page.getByRole("button", { name: "Run Sector", exact: true }).waitFor();
    await waitForRuntime(page, (runtime) => runtime.state === "ready");
    const info = await page.evaluate(() => window.atomDesktop.getInfo()); assert.equal(info.commit, sourceCommit); assert.equal(info.rendererSandboxed, true);
    assert.deepEqual(await app.evaluate(({ app }) => ({ packaged: app.isPackaged, version: app.getVersion() })), { packaged: true, version });
  }
  async function drive(operation, title, target) {
    const receipt = await transport.fileDialog({ operation, title, target, root: nativeRoot });
    assert.equal(receipt.native_widgets_only, true); evidence.dialogs.push(receipt);
  }
  async function choose(pack) {
    if (!await dialog().isVisible()) await command("atom-dataset-add-manifest");
    else await dialog().getByRole("button", { name: "Choose manifest…", exact: true }).click();
    await drive("open", "Add A.T.O.M dataset pack", path.join(pack.directory, "manifest.json"));
    await dialog().getByRole("region", { name: "Selected dataset pack" }).waitFor();
  }
  async function register(mode) {
    if (mode === "reference") await dialog().getByLabel("Reference this folder (advanced)").check();
    else assert.equal(await dialog().getByLabel("Copy into A.T.O.M (recommended)").isChecked(), true);
    await dialog().getByRole("button", { name: mode === "reference" ? "Register reference" : "Copy and register", exact: true }).click();
    await dialog().getByText(/Dataset registered/).waitFor();
    await until(async () => !(await registry()).busy, "Full dataset registration did not finish");
  }
  async function activate(id) {
    await dialog().locator(".native-dataset-entry").filter({ hasText: id }).getByRole("button").click();
    await until(async () => (await meta())?.dataset?.id === id, "Full dataset did not activate", 60_000);
    await until(async () => !(await registry()).busy && await dialog().getByRole("button", { name: "Close", exact: true }).isEnabled(), "Dataset activation did not settle");
  }
  async function exported(name) {
    const file = path.join(documents, name);
    await command("atom-project-export"); await drive("save", "Export project copy", file);
    await until(() => page.getByRole("button", { name: "Save As", exact: true }).isEnabled(), "Dataset-bound Project export did not finish");
    await page.keyboard.press("Escape");
    return importProjectFile(await fs.readFile(file, "utf8"));
  }
  async function quit() {
    const tree = await transport.processTree(app.process().pid); owned = tree.processes.map((row) => row.pid);
    assert.equal(tree.processes.filter((row) => row.executable === "atom-api").length, 1);
    await app.evaluate(({ app }) => app.quit());
    let timer;
    try { await Promise.race([app.close(), new Promise((_, reject) => { timer = setTimeout(() => reject(new Error("Dataset ordinary Quit exceeded 15 seconds")), 15_000); })]); }
    finally { clearTimeout(timer); }
    app = null; await transport.assertExited(owned); owned = [];
  }
  try {
    evidence.phase = "full-layer fixtures";
    const managed = await fixture("Managed Ü", "qualification-managed-full"), reference = await fixture("Reference İ", "qualification-reference-full");
    evidence.fixture_manifest_sha256 = { managed: managed.manifest_sha256, reference: reference.manifest_sha256 };
    await launch(); assert.equal((await meta()).dataset.id, originalManifest.id);
    await until(() => page.getByRole("button", { name: "Run Sector", exact: true }).isEnabled(), "Original bound Project did not restore");
    await page.getByRole("button", { name: /^Project menu,/ }).click(); await page.getByRole("button", { name: "Save Version", exact: true }).click();
    await page.getByText("Version saved", { exact: true }).waitFor(); await page.keyboard.press("Escape");
    const originalProject = await exported("Before dataset switch.atom-project.json"); assert.equal(originalProject.datasetRef.id, originalManifest.id);
    evidence.phase = "real manifest chooser and managed registration";
    await choose(managed); await register("managed");
    const entry = (await registry()).datasets.find((row) => row.id === managed.manifest.id); assert.equal(entry.mode, "managed");
    assert.equal(await fs.stat(path.join(entry.location, "unrelated-private.txt")).then(() => true, () => false), false);
    assert.equal(sha256(await fs.readFile(path.join(managed.directory, "manifest.json"))), managed.manifest_sha256);
    for (const layer of ["towers", "buildings"]) assert.equal(sha256(await fs.readFile(path.join(managed.directory, managed.manifest.files[layer]))), originalManifest.sha256[originalManifest.files[layer]]);
    assert.equal(await fs.readFile(path.join(managed.directory, "unrelated-private.txt"), "utf8"), "not a declared dataset file");
    await fs.rm(managed.directory, { recursive: true }); await activate(managed.manifest.id);
    assert.deepEqual((await meta()).dataset.sha256, originalManifest.sha256); evidence.managed_copy_independent_full_hashes = true;
    evidence.phase = "changed reference hash preserves active full pack";
    await choose(reference); await register("reference");
    const layer = path.join(reference.directory, reference.manifest.files.towers), bytes = await fs.readFile(layer);
    try {
      await fs.writeFile(layer, "corrupt owned reference fixture");
      await dialog().locator(".native-dataset-entry").filter({ hasText: reference.manifest.id }).getByRole("button").click();
      await dialog().getByRole("alert").filter({ hasText: /missing, changed, or unreadable/ }).waitFor();
      assert.equal((await meta()).dataset.id, managed.manifest.id); assert.deepEqual((await meta()).dataset.sha256, originalManifest.sha256);
    } finally { await fs.writeFile(layer, bytes); }
    await activate(reference.manifest.id); assert.deepEqual((await meta()).dataset.sha256, originalManifest.sha256);
    evidence.changed_reference_rejected_then_explicit_valid_activation = true;
    await activate(managed.manifest.id); await dialog().getByRole("button", { name: "Close", exact: true }).click();
    const retained = await exported("After dataset switch.atom-project.json"); assert.deepEqual(retained.datasetRef, originalProject.datasetRef);
    evidence.bound_project_retained_original_dataset_identity = true;
    evidence.phase = "ordinary Quit and selected-pack persistence";
    await quit(); await launch(); assert.equal((await meta()).dataset.id, managed.manifest.id); assert.deepEqual((await meta()).dataset.sha256, originalManifest.sha256);
    assert.equal(sha256(await fs.readFile(path.join(canonical, "manifest.json"))), evidence.canonical_manifest_sha256);
    assert.equal(sha256(await fs.readFile(path.join(reference.directory, "manifest.json"))), reference.manifest_sha256);
    for (const layer of ["towers", "buildings"]) {
      assert.equal(sha256(await fs.readFile(path.join(canonical, originalManifest.files[layer]))), originalManifest.sha256[originalManifest.files[layer]]);
      assert.equal(sha256(await fs.readFile(path.join(reference.directory, reference.manifest.files[layer]))), originalManifest.sha256[originalManifest.files[layer]]);
    }
    assert.deepEqual(evidence.rf_posts, []); await quit(); evidence.selection_persisted_without_rf_and_owned_exit = true; evidence.result = "PASS";
  } catch (error) {
    evidence.failure = error.message;
    evidence.failure_frame = await transport.captureFailureFrame().catch(() => ({ captured: false }));
    throw error;
  }
  finally { if (app) { await app.evaluate(({ app }) => app.exit()).catch(() => {}); await app.close().catch(() => {}); if (owned.length) await transport.assertExited(owned); } }
}
