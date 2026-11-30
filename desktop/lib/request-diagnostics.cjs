"use strict";
const { isAppURL, isTrustedDocument } = require("./policy.cjs");

// Report only a denied, fixed bundled asset request. Never retain a URL,
// filename, frame ID, body, header or user document. Reporting cannot authorize
// a request, throw into the request callback or grow with repeated denials.
function createRequestDiagnostics(record) {
  let remaining = 10;
  return function rejected(details, contents, initialDocumentPending = false) {
    if (!remaining) return false;
    try {
      if (!["script", "stylesheet"].includes(details.resourceType) || !isAppURL(details.url)) return false;
      const url = new URL(details.url);
      if (url.search || !/^\/assets\/[A-Za-z0-9_-]+\.(?:js|css)$/.test(url.pathname)) return false;
      remaining--;
      const live = Boolean(contents && !contents.isDestroyed());
      const frame = details.frame, main = live ? contents.mainFrame : null;
      const both = Boolean(frame && main);
      const documentURL = live ? contents.getURL() : undefined;
      record({ resource_type: details.resourceType, contents_live: live,
        owned_contents: Boolean(live && details.webContentsId === contents.id),
        document_trusted: Boolean(live && isTrustedDocument(documentURL)),
        initial_document_pending: initialDocumentPending === true,
        document_uncommitted: Boolean(live && ["", "about:blank"].includes(documentURL)),
        frame_document_uncommitted: Boolean(frame && ["", "about:blank"].includes(frame.url)),
        frame_present: Boolean(frame), frame_matches_main: Boolean(both && frame === main),
        frame_document_trusted: Boolean(frame && isTrustedDocument(frame.url)),
        main_document_trusted: Boolean(main && isTrustedDocument(main.url)),
        frame_process_matches: Boolean(both && Number.isInteger(frame.processId) && frame.processId >= 0 && frame.processId === main.processId),
        frame_routing_matches: Boolean(both && Number.isInteger(frame.routingId) && frame.routingId >= 0 && frame.routingId === main.routingId) });
      return true;
    } catch { return false; }
  };
}

module.exports = { createRequestDiagnostics };
