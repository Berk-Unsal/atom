import assert from "node:assert/strict";
import test from "node:test";
import net from "node:net";
import { nativeChooserFailure, nativePrintFailure } from "./qualification-support.mjs";
import { runNativePrint } from "./fresh-gnome-print-transport.mjs";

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

test("Print helper permits real host socket forwarding while waiting for native output", async (t) => {
  let forwarded = 0;
  const server = net.createServer((socket) => {
    socket.on("data", (bytes) => { assert.equal(bytes.toString(), "native-window-ready"); forwarded++; socket.end("observed"); });
  });
  await new Promise((resolve, reject) => { server.once("error", reject); server.listen(0, "127.0.0.1", resolve); });
  t.after(() => new Promise((resolve) => server.close(resolve)));
  const child = `const net=require('node:net');
    const timer=setTimeout(()=>process.exit(2),3000);
    const socket=net.connect(${server.address().port},'127.0.0.1',()=>socket.write('native-window-ready'));
    socket.on('data',bytes=>{if(bytes.toString()!=='observed')process.exit(3);clearTimeout(timer);console.log(JSON.stringify({native_widgets_only:true,input_requests:1}));});`;
  assert.deepEqual(await runNativePrint(process.execPath, ["-e", child]), { native_widgets_only: true, input_requests: 1 });
  assert.equal(forwarded, 1);
});

test("async Print helper preserves bounded native error facts and hides its private command", async () => {
  const child = "process.stderr.write('Traceback /private/control.json\\nAssertionError: Native Print not ready\\n');process.exit(1)";
  await assert.rejects(runNativePrint(process.execPath, ["-e", child]), { message: "Owned guest native Print failed: AssertionError: Native Print not ready" });
  await assert.rejects(runNativePrint(process.execPath, ["-e", "process.stderr.write('private command details');process.exit(4)"]), { message: "Owned guest native Print failed: exit 4" });
});
