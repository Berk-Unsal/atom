import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { createInterface } from "node:readline";

export function validateLocationRequest(request, expected, state) {
  assert.deepEqual(Object.keys(request).sort(), ["kind", "pid", "title"]);
  assert.equal(request.kind, "native-location");
  assert.equal(expected.operation, "open");
  assert.equal(request.title, expected.title);
  assert.ok(Number.isSafeInteger(request.pid) && request.pid > 0);
  assert.equal(state.requested, false, "Native Location input must never be replayed");
  state.requested = true;
}

export async function runNativeChooser(command, args, expected, location) {
  const child = spawn(command, args, { stdio: ["pipe", "pipe", "pipe"] });
  const lines = createInterface({ input: child.stdout });
  const state = { requested: false };
  let stderr = "", receipt, failure, hostDetail;
  child.stderr.on("data", (chunk) => { stderr = (stderr + chunk).slice(-128 * 1024); });
  child.stdin.on("error", () => {}); // A closing native helper may already have closed its input.
  const terminal = new Promise((resolve) => {
    child.once("error", () => resolve(null));
    child.once("close", (code) => resolve(code));
  });
  const timeout = setTimeout(() => child.kill("SIGTERM"), 35_000);
  try {
    for await (const line of lines) {
      assert.ok(line.length <= 128 * 1024, "Native helper response exceeded its bound");
      const value = JSON.parse(line);
      if (value.kind === "native-location") {
        validateLocationRequest(value, expected, state);
        const response = await location();
        assert.deepEqual(response, { kind: "native-location", input_requests: 1, input_sent: true });
        child.stdin.write(JSON.stringify(response) + "\n");
      } else {
        assert.equal(receipt, undefined, "Native chooser returned multiple receipts");
        receipt = value;
      }
    }
  } catch (error) {
    failure = true;
    hostDetail = String(error?.stderr || "").split("\n").findLast((line) => /^RuntimeError: Native Location (guard|label observations):/.test(line))?.slice(0, 4096);
    child.stdin.end();
  }
  const status = await terminal;
  clearTimeout(timeout);
  if (hostDetail) stderr += "\n" + hostDetail;
  if (failure || status !== 0 || !receipt) throw { status, stderr };
  assert.equal(receipt.title, expected.title);
  assert.equal(receipt.operation, expected.operation);
  assert.equal(receipt.target, expected.target);
  assert.equal(receipt.native_widgets_only, true);
  return receipt;
}
