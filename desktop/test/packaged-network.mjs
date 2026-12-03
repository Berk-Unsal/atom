// Functional network smoke in the actual assembled/installed app. No RF limit
// override, privileged app probe, response replacement or timing acceptance.
import assert from "node:assert/strict";
import fs from "node:fs/promises";
import path from "node:path";
import { isDeepStrictEqual } from "node:util";
import { launchNative } from "./native-launch.mjs";
import { waitForRuntime } from "./runtime-wait.mjs";
import { processTree, assertExited, sleep, sha256 } from "./qualification-support.mjs";
import { DEFAULT_SIMULATION } from "../../frontend-react/src/generated/policy.js";
import { createDefaultOptimizationConfig } from "../../frontend-react/src/utils/optimizationConfig.js";
import { buildNetworkOptimizationPayload } from "../../frontend-react/src/utils/requestPayloads.js";
import { createProjectWorkspace, updateProjectDraft, exportProjectFile, datasetReference,
  PROJECT_DATABASE_NAME, PROJECT_OBJECT_STORE_NAME, PROJECT_WORKSPACE_KEY } from "../../frontend-react/src/utils/projectStore.js";
import nativePathsModule from "../lib/native-paths.cjs";

const activeProject = (page) => page.evaluate(({ database, store, key }) => new Promise((resolve, reject) => {
  const request = indexedDB.open(database, 1);
  request.onerror = () => reject(new Error("Cannot inspect private network workspace"));
  request.onsuccess = () => {
    const db = request.result, read = db.transaction(store).objectStore(store).get(key);
    read.onerror = () => { db.close(); reject(new Error("Cannot read private network workspace")); };
    read.onsuccess = () => { const state = read.result; db.close(); resolve(state?.projects?.find((project) => project.id === state.activeProjectId)); };
  };
}), { database: PROJECT_DATABASE_NAME, store: PROJECT_OBJECT_STORE_NAME, key: PROJECT_WORKSPACE_KEY });

async function until(predicate, message) {
  const deadline = Date.now() + 30_000;
  while (Date.now() < deadline) { if (await predicate()) return; await sleep(50); }
  throw new Error(message);
}

export async function packagedNetworkSmoke({ executable, scratch, sourceCommit, version, installedSession, evidence, launchApplication = launchNative, observeProcesses = processTree, verifyExited = assertExited }) {
  const workspace = await fs.mkdtemp(path.join(scratch, "packaged-network-"));
  const home = path.join(workspace, "Network home — çığ spaces"), file = path.join(workspace, "Eight Cells — çığ.atom-project.json");
  const env = { ...process.env, HOME: home, PATH: "/usr/bin:/bin", XDG_DATA_HOME: path.join(home, "data"), XDG_CONFIG_HOME: path.join(home, "config"),
    XDG_CACHE_HOME: path.join(home, "cache"), XDG_STATE_HOME: path.join(home, "state"),
    ATOM_DESKTOP_TEST_PROFILE: path.join(workspace, "must-not-use"), ATOM_DESKTOP_TEST_RESOURCES: "/nonexistent", ATOM_DESKTOP_DEV_SERVER: "http://127.0.0.1:1" };
  delete env.ELECTRON_RUN_AS_NODE;
  const expectedPaths = nativePathsModule.nativePaths({ packaged: true, home, env });
  const requests = [], responses = [];
  let app, page, owned = [], initialGeneration;
  Object.assign(evidence, { scope: "Actual production package; supplied project chooser response, real UI Evaluate/Optimize and Canvas, isolated profile and ordinary Quit. Functional smoke, not a performance/physical-display result.", phase: "startup", rf_posts: [], endpoints: {} });
  async function launch() {
    app = await launchApplication({ executablePath: executable, cwd: home, args: installedSession === "wayland" ? ["--ozone-platform=wayland"] : [], env, chromiumSandbox: true, timeout: 60_000 });
    page = await app.firstWindow();
    page.setDefaultTimeout(30_000);
    page.on("request", (request) => {
      if (request.method() !== "POST" || !request.url().startsWith("app://atom/api/")) return;
      const endpoint = new URL(request.url()).pathname;
      requests.push({ endpoint, body: request.postDataJSON() }); evidence.rf_posts.push(endpoint);
    });
    page.on("response", (response) => {
      if (response.request().method() === "POST" && response.url().startsWith("app://atom/api/")) responses.push({ endpoint: new URL(response.url()).pathname, status: response.status() });
    });
    await page.waitForURL("app://atom/"); await page.waitForLoadState("domcontentloaded");
    await page.getByRole("button", { name: "Simulate workspace", exact: true }).waitFor();
    const runtime = await waitForRuntime(page, (state) => state.state === "ready");
    owned = (await observeProcesses(app.process().pid)).processes.map((row) => row.pid);
    // Wayland configures native decorations asynchronously when the initially
    // hidden window is shown. Request client geometry after actual visibility,
    // then observe its renderer acknowledgement before accepting the viewport.
    await until(() => app.evaluate(({ BrowserWindow }) => BrowserWindow.getAllWindows()[0]?.isVisible()), "Packaged network window was not shown");
    const owner = await app.browserWindow(page);
    try { await owner.evaluate((window) => window.setContentSize(1440, 900)); }
    finally { await owner.dispose(); }
    await page.waitForFunction(() => innerWidth === 1440 && innerHeight === 900);
    const info = await page.evaluate(() => window.atomDesktop.getInfo());
    assert.equal(info.commit, sourceCommit); assert.equal(info.rendererSandboxed, true);
    assert.deepEqual(await app.evaluate(({ app }) => ({ packaged: app.isPackaged, version: app.getVersion(), profile: app.getPath("userData") })),
      { packaged: true, version, profile: expectedPaths.profile });
    evidence.viewport = await page.evaluate(() => ({ width: innerWidth, height: innerHeight }));
    assert.deepEqual(evidence.viewport, { width: 1440, height: 900 });
    assert.equal(await fs.stat(env.ATOM_DESKTOP_TEST_PROFILE).then(() => true, () => false), false);
    return runtime;
  }
  async function cleanFile() {
    const expected = await fs.stat(file);
    const states = await page.evaluate(async () => (await window.atomDesktop.getProjectFileState()).value);
    for (const state of states) {
      if (!state.path || state.dirty) continue;
      const actual = await fs.stat(state.path).catch(() => null);
      if (actual?.dev === expected.dev && actual?.ino === expected.ino) return true;
    }
    return false;
  }
  async function quit() {
    const child = app.process(), tree = await observeProcesses(child.pid);
    assert.equal(tree.processes.filter((row) => row.executable === "atom-api").length, 1);
    owned = [...new Set([...owned, ...tree.processes.map((row) => row.pid)])];
    let prompt = false, stderr = "";
    const observe = (chunk) => { stderr = (stderr + chunk.toString()).slice(-256); if (stderr.includes("ATOM_NETWORK_UNEXPECTED_DIRTY_PROMPT")) prompt = true; };
    child.stderr.on("data", observe);
    await app.evaluate(({ app, dialog }) => { dialog.showMessageBox = async () => { process.stderr.write("ATOM_NETWORK_UNEXPECTED_DIRTY_PROMPT\n"); return { response: 0 }; }; app.quit(); });
    let timer;
    try {
      await Promise.race([app.close(), new Promise((_, reject) => { timer = setTimeout(() => reject(new Error(prompt ? "Clean network Quit asked about unsaved files" : "Network ordinary Quit did not exit")), 15_000); })]);
      assert.equal(prompt, false);
    } finally { clearTimeout(timer); child.stderr.off("data", observe); }
    app = null; await verifyExited(owned); owned = [];
  }
  try {
    await fs.mkdir(home, { recursive: true, mode: 0o700 });
    initialGeneration = (await launch()).generation;
    const [meta, towers] = await page.evaluate(async () => {
      const runtime = await window.atomDesktop.getRuntime();
      const read = async (endpoint) => {
        const response = await fetch(endpoint, { headers: { "x-atom-client": "1", "x-atom-runtime-generation": runtime.generation }, signal: AbortSignal.timeout(30_000) });
        if (!response.ok) throw new Error("Packaged network fixture metadata unavailable");
        return response.json();
      };
      return Promise.all([read("/api/meta"), read("/api/towers")]);
    });
    const cells = towers.features.map((feature) => ({ id: String(feature.id ?? `${feature.properties?.radio_type}-${feature.properties?.cell_id}`), cellId: feature.properties?.cell_id,
      coordinates: feature.geometry.coordinates, radioType: feature.properties?.radio_type, isSimulated: Boolean(feature.properties?.is_simulated), inventorySource: "dataset", editable: true }))
      .sort((a, b) => ((a.coordinates[0] - 32.85) ** 2 + (a.coordinates[1] - 39.92) ** 2) - ((b.coordinates[0] - 32.85) ** 2 + (b.coordinates[1] - 39.92) ** 2) || a.id.localeCompare(b.id)).slice(0, 8);
    assert.equal(cells.length, 8);
    const optimization = createDefaultOptimizationConfig(), settings = { ...DEFAULT_SIMULATION };
    const state = createProjectWorkspace(datasetReference(meta));
    const project = updateProjectDraft({ ...state.projects[0], name: "Packaged eight-Cell qualification" }, { plan: { settings, inventory: cells, planningMode: "network", selectedTowerId: cells[0].id,
      selectedNetworkTowerIds: cells.map((cell) => cell.id), networkAzimuths: {}, optimizationConfig: optimization }, requiresRerun: true });
    await fs.writeFile(file, exportProjectFile(project));
    evidence.cell_ids = cells.map((cell) => cell.id);
    const expectedTowers = buildNetworkOptimizationPayload(cells, settings, {}, optimization).towers;
    evidence.phase = "import";
    await app.evaluate(({ Menu, dialog }, file) => { dialog.showOpenDialog = async () => ({ canceled: false, filePaths: [file] });
      dialog.showMessageBox = async () => ({ response: 0 }); Menu.getApplicationMenu().getMenuItemById("atom-project-open").click(); }, file);
    await page.getByRole("button", { name: "Network mode, 8 selected", exact: true }).waitFor(); await page.keyboard.press("Escape");
    // Open imports an independent editable copy; its new local identity must
    // persist, while Cell identities and scientific inputs remain unchanged.
    let imported;
    await until(async () => {
      imported = await activeProject(page);
      return imported?.name === `${project.name} (Imported)` && imported?.draft?.plan?.planningMode === "network";
    }, "The eight-Cell project was not activated");
    assert.notEqual(imported.id, project.id);
    assert.deepEqual(imported.draft.plan.selectedNetworkTowerIds, cells.map((cell) => cell.id));
    for (const cell of cells) {
      const actual = imported.draft.plan.inventory.find((item) => item.id === cell.id);
      assert.ok(actual, "Imported inventory must preserve each declared Cell");
      for (const key of Object.keys(cell)) assert.deepEqual(actual[key], cell[key]);
    }
    assert.equal(sha256(JSON.stringify(buildNetworkOptimizationPayload(imported.draft.plan.inventory, imported.draft.plan.settings,
      imported.draft.plan.networkAzimuths, imported.draft.plan.optimizationConfig).towers)), sha256(JSON.stringify(expectedTowers)));
    evidence.import_created_independent_project_with_same_cell_inputs = true;
    for (const [button, endpoint] of [["Evaluate Network", "/api/evaluate-network"], ["Optimize Network", "/api/optimize-network"]]) {
      evidence.phase = button;
      await page.getByRole("button", { name: "Simulate workspace", exact: true }).click(); await page.locator("#stage-tool-simulate-propagation").click();
      const start = requests.length, responseStart = responses.length;
      const [response] = await Promise.all([page.waitForResponse((reply) => reply.url() === `app://atom${endpoint}` && reply.request().method() === "POST", { timeout: 90_000 }),
        page.getByRole("button", { name: button, exact: true }).click()]);
      assert.equal(response.status(), 200); assert.equal(Number(response.headers()["ratelimit-limit"]), 20);
      await page.locator(".run-state").filter({ hasText: /^Ready$/ }).waitFor({ timeout: 120_000 });
      const phase = requests.slice(start);
      assert.deepEqual(phase.map((row) => row.endpoint), [endpoint, ...Array(8).fill("/api/simulate")]);
      assert.equal(sha256(JSON.stringify(phase[0].body.towers)), sha256(JSON.stringify(expectedTowers)), "Network request must contain the eight declared Cells");
      const coordinates = (items) => items.map((item) => JSON.stringify([item.tower_lon, item.tower_lat])).sort();
      assert.equal(sha256(JSON.stringify(coordinates(phase.slice(1).map((row) => row.body)))), sha256(JSON.stringify(coordinates(expectedTowers))), "Ray maps must cover the declared Cell locations");
      assert.deepEqual(responses.slice(responseStart).map((row) => row.status), Array(9).fill(200));
      // CDP does not retain every large optimizer body. Functional acceptance
      // uses the real UI completion, requests, statuses and painted ray maps;
      // the separate RF-parity suite compares native/standalone JSON bodies.
      evidence.endpoints[endpoint] = { status: 200, map_simulations: 8, request_sha256: sha256(response.request().postData()) };
    }
    evidence.phase = "Canvas";
    const view = page.getByRole("button", { name: "Map view options", exact: true });
    const rays = async () => {
      const quick = page.locator(".map-visualization-quick-controls").getByRole("button", { name: "Propagation rays layer", exact: true });
      if (await quick.isVisible()) return quick;
      if (await view.getAttribute("aria-expanded") !== "true") await view.click();
      return page.locator("#map-view-menu").getByRole("button", { name: "Propagation rays layer", exact: true });
    };
    if (await (await rays()).getAttribute("aria-pressed") !== "true") await (await rays()).click();
    if (await view.getAttribute("aria-expanded") !== "true") await view.click();
    await page.getByRole("combobox", { name: "Ray scope", exact: true }).selectOption("all"); await page.keyboard.press("Escape");
    const drawer = page.getByRole("button", { name: "Close tool drawer", exact: true }); if (await drawer.isVisible()) await drawer.click();
    assert.equal(await page.locator(".tower-order-badge").count(), 8);
    const raster = () => page.evaluate(async () => Promise.all([...document.querySelectorAll(".leaflet-overlay-pane canvas")].map(async (canvas) => {
      const pixels = canvas.getContext("2d").getImageData(0, 0, canvas.width, canvas.height).data;
      let painted = 0; for (let i = 3; i < pixels.length; i += 4) if (pixels[i]) painted++;
      const hash = await crypto.subtle.digest("SHA-256", pixels);
      return { width: canvas.width, height: canvas.height, painted_pixels: painted, sha256: [...new Uint8Array(hash)].map((byte) => byte.toString(16).padStart(2, "0")).join("") };
    })));
    const paint = () => page.evaluate(() => new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve))));
    await paint(); evidence.rays_on_canvas = await raster(); assert.ok(evidence.rays_on_canvas.some((row) => row.painted_pixels > 0));
    await (await rays()).click(); await paint(); evidence.rays_off_canvas = await raster(); assert.notDeepEqual(evidence.rays_on_canvas, evidence.rays_off_canvas);
    await (await rays()).click(); await page.keyboard.press("Escape");
    assert.equal((await page.evaluate(() => window.atomDesktop.getRuntime())).generation, initialGeneration);
    evidence.same_runtime_generation = true;
    evidence.phase = "Save Version";
    await page.getByRole("button", { name: /^Project menu,/ }).click();
    await page.getByRole("button", { name: "Save Version", exact: true }).click();
    await page.getByText("Version saved", { exact: true }).waitFor(); await page.keyboard.press("Escape");
    const versioned = await activeProject(page);
    const scenario = versioned.scenarios.find((item) => item.id === versioned.activeScenarioId);
    assert.equal(scenario?.plan?.planningMode, "network");
    assert.deepEqual(scenario.plan.selectedNetworkTowerIds, cells.map((cell) => cell.id));
    assert.ok(scenario.artifacts?.networkOptimization, "Saved network Version must retain its optimizer result");
    evidence.saved_version_retains_network_result = true;
    evidence.phase = "save";
    await app.evaluate(({ Menu }) => Menu.getApplicationMenu().getMenuItemById("atom-project-save").click());
    await until(cleanFile, "Network Save did not establish a clean association");
    const saved = await fs.readFile(file); assert.equal(JSON.parse(saved).schemaVersion, 3);
    evidence.saved_project = { bytes: saved.length, sha256: sha256(saved) };
    await quit();
    evidence.phase = "relaunch";
    assert.notEqual((await launch()).generation, initialGeneration);
    await page.getByRole("button", { name: "Network mode, 8 selected", exact: true }).waitFor();
    await until(cleanFile, "Network association was not restored");
    const restored = await activeProject(page);
    assert.equal(restored.id, imported.id);
    assert.ok(isDeepStrictEqual(JSON.parse(exportProjectFile(restored)), JSON.parse(saved)), "Network project changed across packaged relaunch");
    assert.equal(sha256(await fs.readFile(file)), evidence.saved_project.sha256);
    assert.deepEqual(evidence.rf_posts, ["/api/evaluate-network", ...Array(8).fill("/api/simulate"), "/api/optimize-network", ...Array(8).fill("/api/simulate")]);
    evidence.relaunch_preserved_project_and_file_without_rf = true;
    await quit(); evidence.ordinary_quit_and_owned_cleanup = true; evidence.result = "PASS";
  } catch (error) {
    evidence.result = "FAIL"; evidence.failure = error.message;
    evidence.window_state = await app?.evaluate(({ BrowserWindow }) => BrowserWindow.getAllWindows().map((window) => ({ visible: window.isVisible(), minimized: window.isMinimized(), bounds: window.getBounds() }))).catch(() => null);
    evidence.run_state = await page?.locator(".run-state").allTextContents().catch(() => null);
    throw error;
  } finally {
    if (app) { const tree = await observeProcesses(app.process().pid); owned = [...new Set([...owned, ...tree.processes.map((row) => row.pid)])]; await app.evaluate(({ app }) => app.exit()).catch(() => {}); await app.close().catch(() => {}); await verifyExited(owned); }
    await fs.rm(workspace, { recursive: true, force: true });
  }
}
