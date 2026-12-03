import assert from "node:assert/strict";
import { EventEmitter } from "node:events";
import test from "node:test";
import { observeNativePrint } from "./fresh-gnome-print-observation.mjs";

test("real Print options, receiver, callback values and return are unchanged", () => {
  const app = new EventEmitter(); observeNativePrint({ app });
  const options = { silent: false, printBackground: true, pageSize: "A4", landscape: false };
  const receiver = {}, contents = { print(received, callback) {
    assert.equal(this, contents); assert.equal(received, options);
    callback.call(receiver, false, "Invalid printer settings"); return "native return";
  } };
  app.emit("browser-window-created", {}, { webContents: contents });
  const calls = [];
  assert.equal(contents.print(options, function (...values) { calls.push([this, values]); }), "native return");
  assert.deepEqual(calls, [[receiver, [false, "Invalid printer settings"]]]);
  assert.deepEqual(globalThis.__atomFreshPrintObservations, [{ invoked: true, callbacks: 1, success: false, reason: "Invalid printer settings" }]);
});

test("native exceptions propagate once and arbitrary details are excluded", () => {
  const app = new EventEmitter(); observeNativePrint({ app });
  const error = new Error("private printer path and fixture token"); let calls = 0;
  const contents = { print() { calls++; throw error; } };
  app.emit("browser-window-created", {}, { webContents: contents });
  assert.throws(() => contents.print({}, () => {}), (value) => value === error);
  assert.equal(calls, 1);
  assert.deepEqual(globalThis.__atomFreshPrintObservations, [{ invoked: true, callbacks: 0, threw: true, exception: "Error", reason: "other" }]);
  assert.ok(!JSON.stringify(globalThis.__atomFreshPrintObservations).includes("private"));
});

test("observation count is bounded without suppressing native calls", () => {
  const app = new EventEmitter(); observeNativePrint({ app }); let calls = 0;
  const contents = { print(_options, callback) { calls++; callback(false, "private arbitrary reason"); } };
  app.emit("browser-window-created", {}, { webContents: contents });
  for (let index = 0; index < 12; index++) contents.print({}, () => {});
  assert.equal(calls, 12); assert.equal(globalThis.__atomFreshPrintObservations.length, 8);
  assert.ok(globalThis.__atomFreshPrintObservations.every((row) => row.reason === "other"));
});
