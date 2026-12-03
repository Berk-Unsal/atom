"use strict";
const { test } = require("node:test");
const assert = require("node:assert/strict");
const { EventEmitter } = require("node:events");
const { isAppURL, isTrustedDocument, allowRendererRequest, externalURL, lockNavigation, assertMainFrame } = require("../lib/policy.cjs");

test("custom scheme trust uses the exact authority, never URL.origin=null", () => {
  assert.equal(isAppURL("app://atom/index.html"), true);
  for (const raw of ["app://evil/", "app://atom.evil/", "app://user@atom/", "app://atom:8080/", "https://atom/", "file:///etc/passwd", "data:text/html,", "null", "app://atom@evil/"]) assert.equal(isAppURL(raw), false, raw);
});

test("the session permits only the owned application and approved tile images", () => {
  const contents = { id: 7, mainFrame: {}, isDestroyed: () => false, getURL: () => "app://atom/" };
  const check = (url, resourceType = "xhr", extra = {}, dev = "") => allowRendererRequest({ url, resourceType, webContentsId: 7, frame: contents.mainFrame, ...extra }, contents, dev);
  assert.equal(check("app://atom/", "mainFrame"), true);
  assert.equal(check("app://atom/assets/index.js", "script"), true);
  assert.equal(check("app://atom/api/meta"), true);
  assert.equal(check("https://tile.openstreetmap.org/12/2421/1552.png", "image"), true);
  for (const url of ["https://tiles.stadiamaps.com/tiles/1.png", "https://tile.openstreetmap.org/steal.png", "https://tile.openstreetmap.org/1/2/1.png", "https://tile.openstreetmap.org/20/1/1.png", "https://tile.openstreetmap.org/1/1/1.png?secret=x"]) assert.equal(check(url, "image"), false);
  assert.equal(check("data:image/png;base64,AA==", "image"), true);
  for (const [url, type] of [["https://evil.test/", "mainFrame"], ["app://atom/report.html", "mainFrame"], ["app://atom/", "subFrame"],
    ["file:///etc/passwd", "image"], ["http://127.0.0.1:43210/api/meta", "xhr"], ["https://evil.test/image", "image"],
    ["https://tiles.stadiamaps.com/steal", "xhr"], ["https://tiles.stadiamaps.com/code.js", "script"], ["blob:app://atom/123", "mainFrame"],
    ["ws://127.0.0.1:5173", "webSocket"]]) assert.equal(check(url, type), false, `${type} ${url}`);
  assert.equal(check("app://atom/api/meta", "xhr", { webContentsId: 8 }), false);
  assert.equal(check("app://atom/assets/index.js", "script", { frame: {} }), false);
  assert.equal(check("app://atom/api/meta", "xhr", { frame: null }), false);
  assert.equal(check("ws://127.0.0.1:5173", "webSocket", {}, "http://127.0.0.1:5173"), true);
  assert.equal(check("ws://evil.test:5173", "webSocket", {}, "http://127.0.0.1:5173"), false);
  contents.getURL = () => "https://evil.test/";
  assert.equal(check("app://atom/api/meta"), false);
});

test("native authority belongs only to the trusted application document", () => {
  for (const raw of ["app://atom/", "app://atom/index.html", "app://atom/#review"]) assert.equal(isTrustedDocument(raw), true);
  for (const raw of ["app://atom/report.html", "app://atom/assets/report.html", "app://atom/?html=untrusted", "app://evil/", "about:blank", "blob:app://atom/123"]) assert.equal(isTrustedDocument(raw), false, raw);
});

test("host-started initial navigation can load its own main-frame bundle before document commit", () => {
  for (const documentURL of ["", "about:blank"]) for (const frameURL of ["", "about:blank"]) {
    const frame = { url: frameURL };
    const contents = { id: 7, mainFrame: frame, isDestroyed: () => false, getURL: () => documentURL };
    for (const [resourceType, asset] of [["script", "index-DTjpacsW.js"], ["stylesheet", "index-Hash.css"]]) {
      const details = { method: "GET", url: `app://atom/assets/${asset}`, resourceType, webContentsId: 7, frame };
      assert.equal(allowRendererRequest(details, contents, "", true), true, `${documentURL}/${frameURL}/${asset}`);
      assert.equal(allowRendererRequest(details, contents), false, "The allowance ends with the host's initial navigation");
    }
    assert.throws(() => assertMainFrame({ sender: contents, senderFrame: frame }, { webContents: contents, isDestroyed: () => false }),
      "Loading a bootstrap asset must not authorize IPC from an uncommitted document");
  }
});

test("initial-navigation allowance cannot grant foreign frames, Workers, APIs or arbitrary resources", () => {
  const frame = { url: "about:blank" };
  const contents = { id: 7, mainFrame: frame, isDestroyed: () => false, getURL: () => "" };
  const request = { method: "GET", url: "app://atom/assets/index-Hash.js", resourceType: "script", webContentsId: 7, frame };
  const check = (extra = {}, owner = contents, pending = true) => allowRendererRequest({ ...request, ...extra }, owner, "", pending);
  for (const pending of [false, undefined, null, 1, "true"]) assert.equal(allowRendererRequest(request, contents, "", pending), false);
  for (const extra of [{ webContentsId: 8 }, { webContentsId: undefined }, { frame: null }, { frame: { url: "about:blank" } },
    { method: "POST" }, { method: "HEAD" }, { resourceType: "xhr" }, { resourceType: "subFrame" }, { resourceType: "object" },
    { resourceType: "image" }, { resourceType: "font" }, { resourceType: "webSocket" }, { resourceType: "stylesheet" }]) {
    assert.equal(check(extra), false, JSON.stringify(extra));
  }
  for (const url of ["app://atom/api/meta", "app://atom/", "app://atom/report.html", "app://atom/assets/secret.json",
    "app://atom/assets/nested/file.js", "app://atom/assets/index.js?secret=x", "app://atom/assets/index.js#other",
    "app://atom/assets/file%2fsecret.js", "app://atom/assets/index.css", "app://evil/assets/index.js", "app://user@atom/assets/index.js",
    "file:///private/index.js", "https://evil.test/assets/index.js"]) assert.equal(check({ url }), false, url);
  assert.equal(allowRendererRequest(request, undefined, "", true), false);
  assert.equal(check({}, { ...contents, isDestroyed: () => true }), false);
  for (const getURL of [() => "https://evil.test/", () => "app://atom/?untrusted", () => "app://atom/report.html"]) {
    assert.equal(check({}, { ...contents, getURL }), false);
  }
  frame.url = "https://evil.test/"; assert.equal(check(), false);
});

test("disposed native frame access fails closed during the initial navigation", () => {
  const frame = { get url() { throw Error("Disposed frame private details"); } };
  const contents = { id: 7, mainFrame: frame, isDestroyed: () => false, getURL: () => "" };
  const request = { method: "GET", url: "app://atom/assets/index-Hash.js", resourceType: "script", webContentsId: 7, frame };
  assert.equal(allowRendererRequest(request, contents, "", true), false);
  Object.defineProperty(contents, "mainFrame", { get() { throw Error("Disposed main frame"); } });
  assert.equal(allowRendererRequest(request, contents, "", true), false);
});

test("only explicit HTTPS external links are accepted", () => {
  assert.equal(externalURL("https://example.com/docs"), "https://example.com/docs");
  for (const raw of ["file:///etc/passwd", "javascript:alert(1)", "http://example.com", "https://name:secret@example.com", {}, "a".repeat(9000)]) assert.equal(externalURL(raw), null);
});

test("navigation, redirects, subframes and popups cannot replace the trusted app", () => {
  const contents = new EventEmitter();
  contents.setWindowOpenHandler = (handler) => { contents.open = handler; };
  const opened = [];
  lockNavigation(contents, (url) => { opened.push(url); });
  let blocked = 0;
  for (const kind of ["will-navigate", "will-frame-navigate", "will-redirect", "will-attach-webview"]) {
    contents.emit(kind, { preventDefault: () => { blocked++; } }, "https://example.com/");
  }
  assert.equal(blocked, 4);
  assert.deepEqual(opened, ["https://example.com/"]);
  assert.deepEqual(contents.open({ url: "file:///etc/passwd" }), { action: "deny" });
  assert.deepEqual(contents.open({ url: "https://example.com/docs" }), { action: "deny" });
  assert.equal(opened.length, 2);
});

test("native IPC rejects foreign frames, other windows and navigated documents", () => {
  const frame = { url: "app://atom/" };
  const contents = { mainFrame: frame };
  const window = { webContents: contents, isDestroyed: () => false };
  assert.doesNotThrow(() => assertMainFrame({ sender: contents, senderFrame: frame }, window));
  assert.throws(() => assertMainFrame({ sender: contents, senderFrame: { url: frame.url } }, window));
  assert.throws(() => assertMainFrame({ sender: {}, senderFrame: frame }, window));
  frame.url = "https://evil.example/";
  assert.throws(() => assertMainFrame({ sender: contents, senderFrame: frame }, window));
});
