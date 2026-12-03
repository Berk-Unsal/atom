"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const { createRequestDiagnostics } = require("../lib/request-diagnostics.cjs");

function fixture() {
  const frame = { url: "app://atom/", processId: 5, routingId: 9 };
  const contents = { id: 7, mainFrame: frame, isDestroyed: () => false, getURL: () => "app://atom/" };
  const details = { resourceType: "script", url: "app://atom/assets/index-Hash.js", webContentsId: 7, frame };
  const records = [], report = createRequestDiagnostics((row) => records.push(row));
  return { frame, contents, details, records, report };
}

test("denied-asset observations distinguish pending document, frame identity and request ownership", () => {
  const { frame, contents, details, records, report } = fixture();
  contents.getURL = () => "";
  assert.equal(report(details, contents, true), true);
  assert.deepEqual(records[0], { resource_type: "script", contents_live: true, owned_contents: true,
    document_trusted: false, initial_document_pending: true, document_uncommitted: true, frame_document_uncommitted: false,
    frame_present: true, frame_matches_main: true, frame_document_trusted: true,
    main_document_trusted: true, frame_process_matches: true, frame_routing_matches: true });
  report({ ...details, frame: { ...frame }, webContentsId: 8 }, contents);
  assert.equal(records[1].owned_contents, false); assert.equal(records[1].frame_matches_main, false);
  assert.equal(records[1].frame_process_matches, true); assert.equal(records[1].frame_routing_matches, true);
});

test("frameless Worker and destroyed/unassociated contents cannot appear to own a frame", () => {
  const { contents, details, records, report } = fixture();
  report({ ...details, frame: null, webContentsId: undefined }, contents);
  assert.equal(records[0].frame_present, false); assert.equal(records[0].frame_matches_main, false);
  assert.equal(records[0].frame_process_matches, false); assert.equal(records[0].frame_routing_matches, false);
  report({ ...details, frame: null }, undefined);
  assert.equal(records[1].contents_live, false); assert.equal(records[1].owned_contents, false);
  contents.isDestroyed = () => true; contents.getURL = () => { throw Error("Destroyed contents must not be read"); };
  assert.equal(report(details, contents), true); assert.equal(records[2].main_document_trusted, false);
});

test("only fixed bundle scripts/styles are observed, with a strict ten-record limit and no private text", () => {
  const { contents, details, records, report } = fixture();
  for (const url of ["app://atom/api/meta", "app://atom/assets/personal/report.js", "app://atom/assets/report.html",
    "app://atom/assets/index.js?token=private", "app://person@atom/assets/index.js", "file:///private/index.js", "https://evil.test/assets/index.js"]) {
    assert.equal(report({ ...details, url }, contents), false, url);
  }
  assert.equal(report({ ...details, resourceType: "xhr" }, contents), false);
  for (let i = 0; i < 15; i++) report({ ...details, url: "app://atom/assets/private-name.js", body: "secret", headers: { token: "secret" } }, contents);
  assert.equal(records.length, 10);
  assert.doesNotMatch(JSON.stringify(records), /private-name|secret|headers|body|url|filename|processId|routingId/);
});

test("stale frame access and broken diagnostics cannot escape into request handling", () => {
  const { details, contents } = fixture();
  const broken = createRequestDiagnostics(() => { throw Error("private sink path"); });
  assert.equal(broken(details, contents), false);
  const stale = { ...details, frame: { get url() { throw Error("Frame was disposed"); } } };
  assert.doesNotThrow(() => broken(stale, contents));
});
