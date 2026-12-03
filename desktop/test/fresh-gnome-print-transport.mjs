// Keep inspector client I/O and new report-target handling live while the
// independent owned-display helper waits for real native Print controls.
import { execFile } from "node:child_process";
import { promisify } from "node:util";
import { nativePrintFailure } from "./qualification-support.mjs";

const run = promisify(execFile);
export async function runNativePrint(command, args) {
  try {
    const { stdout } = await run(command, args, { encoding: "utf8", timeout: 90_000, maxBuffer: 128 * 1024 });
    return JSON.parse(stdout);
  } catch (error) {
    throw new Error(nativePrintFailure({ stderr: error.stderr, status: Number.isInteger(error.code) ? error.code : error.status }));
  }
}
