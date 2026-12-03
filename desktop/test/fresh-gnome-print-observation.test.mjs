import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { EventEmitter } from "node:events";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";
import test from "node:test";
import { observeNativePrint, probeHiddenReport } from "./fresh-gnome-print-observation.mjs";

const require = createRequire(import.meta.url), { ReportFiles } = require("../lib/report-files.cjs");
function install(t) {
  const original = ReportFiles.prototype.output;
  t.after(() => { ReportFiles.prototype.output = original; delete globalThis.__atomFreshPrintObservations; delete globalThis.__atomFreshHiddenReportProbe; });
  const app = new EventEmitter();
  app.getAppPath = () => fileURLToPath(new URL("..", import.meta.url));
  observeNativePrint({ app });
  return app;
}
function request() {
  const bytes = Buffer.from("<!doctype html><h1>private retained report bytes</h1>");
  return { mode: "print", name: "report.html", bytes, sha256: createHash("sha256").update(bytes).digest("hex") };
}
function surface(print) {
  const window = new EventEmitter(); let dead = false;
  Object.assign(window, { show: () => window.emit("show"), isDestroyed: () => dead, destroy: () => { dead = true; window.emit("closed"); }, webContents: { print } });
  return window;
}

test("real ReportFiles calls native Print once with unchanged options and completes", async (t) => {
  install(t); let calls = 0;
  const preview = surface((options, callback) => {
    calls++; assert.deepEqual(options, { silent: false, printBackground: true, pageSize: "A4", landscape: false }); callback(true);
  });
  const createSurface = async () => preview, files = new ReportFiles({ createSurface });
  assert.deepEqual(await files.output(request()), { printed: true, canceled: false });
  assert.equal(calls, 1); assert.equal(files.createSurface, createSurface);
  const observed = globalThis.__atomFreshPrintObservations[0];
  assert.ok(observed.output_invoked && observed.surface_requested && observed.surface_loaded && observed.shown && observed.closed);
  assert.ok(observed.invoked && observed.print_observer_installed && observed.output_resolved && observed.printed);
  assert.equal(observed.callbacks, 1);
  assert.equal(observed.calls, 1);
});

test("failed report load is distinguished before native Print and private text is excluded", async (t) => {
  install(t);
  const error = Object.assign(new Error("private report URL and path"), { code: "ERR_BLOCKED_BY_CLIENT" });
  const files = new ReportFiles({ createSurface: async () => { throw error; } });
  await assert.rejects(files.output(request()), (value) => value === error);
  const observed = globalThis.__atomFreshPrintObservations[0];
  assert.ok(observed.surface_requested && observed.surface_rejected && observed.output_rejected);
  assert.equal(observed.error_code, "ERR_BLOCKED_BY_CLIENT"); assert.equal(observed.invoked, false);
  assert.ok(!JSON.stringify(observed).includes("private"));
});

test("the original output promise and exception propagate unchanged", async (t) => {
  const original = ReportFiles.prototype.output;
  const error = new Error("private fixture exception"), promise = Promise.reject(error);
  ReportFiles.prototype.output = () => promise;
  install(t);
  t.after(() => { ReportFiles.prototype.output = original; });
  const files = new ReportFiles({ createSurface: async () => {} });
  assert.equal(files.output(request()), promise);
  await assert.rejects(promise, (value) => value === error);
  assert.equal(globalThis.__atomFreshPrintObservations[0].reason, "other");
  assert.ok(!JSON.stringify(globalThis.__atomFreshPrintObservations).includes("private"));
});

test("native callbacks and synchronous errors are observed without replay", async (t) => {
  install(t); let calls = 0;
  const canceled = new ReportFiles({ createSurface: async () => surface((_options, callback) => { calls++; callback(false, "Print job canceled"); }) });
  assert.deepEqual(await canceled.output(request()), { canceled: true });
  const error = new TypeError("private native error");
  const failed = new ReportFiles({ createSurface: async () => surface(() => { calls++; throw error; }) });
  await assert.rejects(failed.output(request()), (value) => value === error);
  assert.equal(calls, 2);
  assert.equal(globalThis.__atomFreshPrintObservations[0].reason, "Print job canceled");
  assert.ok(globalThis.__atomFreshPrintObservations[1].threw);
});

test("record count is bounded while every real output still runs", async (t) => {
  install(t); let calls = 0;
  const files = new ReportFiles({ createSurface: async () => surface((_options, callback) => { calls++; callback(true); }) });
  for (let index = 0; index < 12; index++) await files.output(request());
  assert.equal(calls, 12); assert.equal(globalThis.__atomFreshPrintObservations.length, 8);
});

test("passive load events exclude private URLs and release only their own listeners", async (t) => {
  const app = install(t), contents = new EventEmitter(), hooks = {}, isolated = { webRequest: {} };
  const unrelated = () => {};
  app.on("web-contents-created", unrelated);
  for (const name of ["onResponseStarted", "onCompleted", "onErrorOccurred"]) isolated.webRequest[name] = (callback) => { hooks[name] = callback; };
  const error = new Error("Report surface did not load");
  const files = new ReportFiles({ createSurface: async () => {
    app.emit("session-created", isolated); app.emit("web-contents-created", {}, contents);
    for (let i = 0; i < 32; i++) contents.emit("did-start-loading");
    contents.emit("did-fail-load", {}, -20, "private error", "atom-report://private/report.html", true);
    hooks.onErrorOccurred({ url: "atom-report://private/report.html", resourceType: "mainFrame", error: "net::ERR_BLOCKED_BY_CLIENT" });
    hooks.onCompleted({ url: "atom-report://private/report.html", resourceType: "mainFrame", statusCode: 200, error: "net::OK" });
    throw error;
  } });
  await assert.rejects(files.output(request()), (value) => value === error);
  const observed = globalThis.__atomFreshPrintObservations[0];
  assert.equal(observed.load.events.length, 24);
  assert.deepEqual(observed.load.network, [
    { event: "onErrorOccurred", type: "mainFrame", report_scheme: true, error: "net::ERR_BLOCKED_BY_CLIENT" },
    { event: "onCompleted", type: "mainFrame", report_scheme: true, status: 200, error: "net::OK" },
  ]);
  assert.ok(!JSON.stringify(observed).includes("private"));
  assert.deepEqual(app.listeners("web-contents-created"), [unrelated]);
  assert.equal(app.listenerCount("session-created"), 0); assert.equal(contents.eventNames().length, 0);
  assert.ok(Object.values(hooks).every((value) => value === null));
});

test("load failure records numeric codes without arbitrary descriptions", async (t) => {
  const app = install(t), contents = new EventEmitter();
  const files = new ReportFiles({ createSurface: async () => {
    app.emit("web-contents-created", {}, contents);
    contents.emit("did-fail-load", {}, -20, "private description", "private URL", true);
    contents.emit("render-process-gone", {}, { reason: "oom" });
    throw new Error("Report surface did not load");
  } });
  await assert.rejects(files.output(request()));
  assert.deepEqual(globalThis.__atomFreshPrintObservations[0].load.events, [
    { event: "did-fail-load", code: -20, main_frame: true }, { event: "render-process-gone", reason: "oom" },
  ]);
});

test("separate hidden probe preserves actual HTML and security without native Print or acceptance", async (t) => {
  const app = install(t), parent = {}, error = new Error("Report surface did not load");
  const files = new ReportFiles({ createSurface: async () => {
    app.emit("browser-window-created", {}, { getParentWindow: () => parent }); throw error;
  } });
  const payload = request(); await assert.rejects(files.output(payload), (value) => value === error);
  let options, handler, beforeRequest, destroyed = false, seenHTML;
  const isolated = new EventEmitter();
  Object.assign(isolated, { setPermissionRequestHandler() {}, setPermissionCheckHandler() {},
    protocol: { handle: (_scheme, callback) => { handler = callback; }, unhandle() {} },
    webRequest: { onBeforeRequest: (callback) => { beforeRequest = callback; } } });
  function BrowserWindow(value) {
    options = value;
    const window = new EventEmitter(), contents = new EventEmitter();
    contents.id = 31; contents.setWindowOpenHandler = () => {};
    Object.assign(window, { webContents: contents, setMenu() {}, isDestroyed: () => destroyed,
      destroy() { destroyed = true; window.emit("closed"); },
      async loadURL(url) {
        const response = handler({ url, method: "GET" }); seenHTML = await response.text();
        let decision; beforeRequest({ url, webContentsId: 31, resourceType: "mainFrame" }, (value) => { decision = value; });
        assert.deepEqual(decision, { cancel: false });
        assert.ok(response.headers.get("content-security-policy").includes("script-src 'none'"));
      } });
    return window;
  }
  const receipt = await probeHiddenReport({ BrowserWindow, session: { fromPartition: (name) => { assert.ok(!name.startsWith("persist:")); return isolated; } } });
  assert.equal(options.show, false); assert.equal(options.parent, parent);
  assert.equal(options.webPreferences.backgroundThrottling, false);
  assert.equal(options.webPreferences.sandbox, true); assert.equal(options.webPreferences.javascript, false);
  assert.equal(options.webPreferences.contextIsolation, true); assert.equal(options.webPreferences.nodeIntegration, false);
  assert.equal(seenHTML, payload.bytes.toString()); assert.equal(receipt.html_sha256, payload.sha256);
  assert.ok(receipt.loaded && receipt.supporting_only && receipt.original_case_still_failed && destroyed);
  assert.ok(!globalThis.__atomFreshPrintObservations[0].invoked);
  assert.deepEqual(await probeHiddenReport({}), { supporting_only: true, unavailable: true });
});
