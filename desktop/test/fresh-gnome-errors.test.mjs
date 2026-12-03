import assert from "node:assert/strict";
import test from "node:test";
import { nativeChooserFailure, nativePrintFailure } from "./qualification-support.mjs";

test("native chooser failure retains helper facts without copying private command arguments", () => {
  const error = { message: "ssh --nonce private-fixture-value XAUTHORITY=private-session-path", status: 1,
    stderr: "Traceback (most recent call last):\nRuntimeError: native filename observation failed\n" };
  assert.equal(nativeChooserFailure(error), "Owned guest native chooser failed: RuntimeError: native filename observation failed");
  assert.equal(nativeChooserFailure({ ...error, stderr: "AssertionError\n" }), "Owned guest native chooser failed: exit 1");
});

test("native chooser failure bounds helper details and ignores untyped exit data", () => {
  const message = nativeChooserFailure({ stderr: "ChooserActionError: " + "x".repeat(8000) });
  assert.equal(message.length, "Owned guest native chooser failed: ".length + 4096);
  assert.equal(nativeChooserFailure({ status: "private-value" }), "Owned guest native chooser failed: exit unknown");
});

test("Print failure retains the native assertion without copying private control arguments", () => {
  const error = { message: "python3 --control /private/automation.json", status: 1,
    stderr: "Traceback /private/automation.json\nAssertionError: Native Print controls were not identified\n" };
  assert.equal(nativePrintFailure(error), "Owned guest native Print failed: AssertionError: Native Print controls were not identified");
  assert.equal(nativePrintFailure({ ...error, stderr: "foreign private detail" }), "Owned guest native Print failed: exit 1");
  assert.equal(nativePrintFailure({ stderr: "RuntimeError: " + "x".repeat(8000) }).length,
    "Owned guest native Print failed: ".length + 4096);
});
