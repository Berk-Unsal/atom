import assert from "node:assert/strict";

export function ozoneArgument(session) {
  assert.ok(["wayland", "x11"].includes(session), "Unexpected fresh GNOME display session");
  return `--ozone-platform=${session}`;
}

export function guestDisplayArguments(args, session) {
  const platform = ozoneArgument(session);
  assert.ok(Array.isArray(args) && args.every((arg) => typeof arg === "string"));
  const flags = args.filter((arg) => arg.startsWith("--ozone-platform="));
  assert.ok(flags.length <= 1 && (!flags.length || flags[0] === platform), "Conflicting guest display platform");
  return flags.length ? [...args] : [...args, platform];
}

export function validateGuestArguments(args, session) {
  const platform = ozoneArgument(session);
  assert.ok(Array.isArray(args), "Remote application arguments must be an array");
  assert.ok(args.includes("--inspect=0") && args.includes("--remote-debugging-port=0"));
  assert.ok(args.includes(platform) && args.filter((arg) => arg.startsWith("--ozone-platform=")).length === 1,
    "Remote application must use the actual requested GNOME display session");
  const allowed = new Set(["--inspect=0", "--remote-debugging-port=0", "--no-proxy-server",
    "--host-resolver-rules=MAP tile.openstreetmap.org ~NOTFOUND", platform]);
  assert.ok(args.every((arg) => allowed.has(arg)), "Unexpected remote application argument");
}
