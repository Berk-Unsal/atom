import assert from "node:assert/strict";
import test from "node:test";
import { runNativeChooser, validateLocationRequest } from "./fresh-gnome-chooser-transport.mjs";

const expected = { operation: "open", title: "Open A.T.O.M project", target: "/tmp/Çankaya.json" };
const request = { kind: "native-location", title: expected.title, pid: 42 };

test("Location input requires the exact Open request and cannot be replayed", () => {
  for (const value of [{ ...request, pid: -1 }, { ...request, title: "Foreign" }, { ...request, kind: "other" }, { ...request, extra: true }]) {
    const state = { requested: false };
    assert.throws(() => validateLocationRequest(value, expected, state));
    assert.equal(state.requested, false);
  }
  assert.throws(() => validateLocationRequest(request, { ...expected, operation: "save" }, { requested: false }));
  const state = { requested: false };
  validateLocationRequest(request, expected, state);
  assert.throws(() => validateLocationRequest(request, expected, state));
});

test("native helper waits for one actual input acknowledgment before its receipt", async () => {
  const receipt = { ...expected, native_widgets_only: true };
  let inputs = 0;
  const script = `console.log(${JSON.stringify(JSON.stringify(request))});
    process.stdin.once('data', chunk => {
      const value = JSON.parse(chunk);
      if (value.input_requests !== 1 || !value.input_sent) process.exit(1);
      console.log(${JSON.stringify(JSON.stringify(receipt))}); process.exit(0);
    });`;
  assert.deepEqual(await runNativeChooser(process.execPath, ["-e", script], expected, async () => {
    inputs++;
    return { kind: "native-location", input_requests: 1, input_sent: true };
  }), receipt);
  assert.equal(inputs, 1);
});

test("host Location guard facts survive without private callback command arguments", async () => {
  const script = `console.log(${JSON.stringify(JSON.stringify(request))}); process.stdin.resume(); process.stdin.on('end', () => process.exit(1));`;
  await assert.rejects(runNativeChooser(process.execPath, ["-e", script], expected, async () => {
    throw { message: "--control /private/automation.json", stderr: 'Traceback /private/automation.json\nRuntimeError: Native Location label observations: [{"mode":3,"labels":{"select":false}}]\n' };
  }), (error) => {
    assert.ok(error.stderr.includes('"select":false'));
    assert.ok(!error.stderr.includes("private"));
    return true;
  });
});
