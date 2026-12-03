import assert from "node:assert/strict";
import test from "node:test";
import { nativeChooserFailure } from "./qualification-support.mjs";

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
