import assert from "node:assert/strict";
import test from "node:test";
import { guestDisplayArguments, ozoneArgument, validateGuestArguments } from "./fresh-gnome-session.mjs";

const args = (session) => ["--inspect=0", "--remote-debugging-port=0", "--no-proxy-server",
  "--host-resolver-rules=MAP tile.openstreetmap.org ~NOTFOUND", ozoneArgument(session)];

test("actual X11 and Wayland sessions use their matching guarded display platform", () => {
  for (const session of ["x11", "wayland"]) validateGuestArguments(args(session), session);
});

test("the ordinary X11 network fixture receives its real platform without changing shared launch defaults", () => {
  const original = [];
  assert.deepEqual(guestDisplayArguments(original, "x11"), ["--ozone-platform=x11"]);
  assert.deepEqual(original, []);
  assert.deepEqual(guestDisplayArguments(["--ozone-platform=wayland"], "wayland"), ["--ozone-platform=wayland"]);
  assert.throws(() => guestDisplayArguments(["--ozone-platform=wayland"], "x11"), /Conflicting guest display/);
  assert.throws(() => guestDisplayArguments(["--ozone-platform=x11", "--ozone-platform=x11"], "x11"), /Conflicting guest display/);
});

test("an app cannot silently use another session or two display platforms", () => {
  assert.throws(() => validateGuestArguments(args("wayland"), "x11"), /actual requested GNOME/);
  assert.throws(() => validateGuestArguments(args("x11"), "wayland"), /actual requested GNOME/);
  assert.throws(() => validateGuestArguments([...args("x11"), ozoneArgument("wayland")], "x11"), /actual requested GNOME/);
});

test("inspection endpoints and the actual display platform remain mandatory", () => {
  for (const required of ["--inspect=0", "--remote-debugging-port=0", "--ozone-platform=x11"]) {
    assert.throws(() => validateGuestArguments(args("x11").filter((arg) => arg !== required), "x11"));
  }
  assert.throws(() => ozoneArgument("foreign"), /Unexpected fresh GNOME/);
});

test("sandbox bypasses, fixed inspection ports and loaders remain rejected", () => {
  for (const extra of ["--no-sandbox", "--inspect=9229", "--remote-debugging-port=9222", "-r", "/tmp/loader.js", "--force-renderer-accessibility"]) {
    assert.throws(() => validateGuestArguments([...args("x11"), extra], "x11"), /Unexpected remote application argument/);
  }
});
