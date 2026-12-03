import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { EventEmitter } from "node:events";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";
import test from "node:test";
import { observeNativePrint } from "./fresh-gnome-print-observation.mjs";

const require = createRequire(import.meta.url), { ReportFiles } = require("../lib/report-files.cjs");
function install(t) {
  const original = ReportFiles.prototype.output;
  t.after(() => { ReportFiles.prototype.output = original; delete globalThis.__atomFreshPrintObservations; });
  observeNativePrint({ app: { getAppPath: () => fileURLToPath(new URL("..", import.meta.url)) } });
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
