# Desktop security boundary

This describes the Electron host in this directory, not the historical spike,
public installation support or the web/Docker server's deployment policy.

## Authority and transport

- Only the owned main frame at `app://atom/` or `/index.html`, without a query,
  receives the typed preload. Every IPC handler independently checks the sender,
  frame identity and document URL. Other documents, frames and windows cannot
  use it. There is no generic invoke, filesystem, process, destination or restart
  method. Typed project-file operations accept a native dialog choice or a
  previously committed association, never a renderer-provided path. Only the
  selected display path/name and an opaque Open receipt cross to the main frame.
  Report Save/Print integration remains #156.
- Open reads are bounded to 16 MiB, regular UTF-8 files, without following a
  replaced symlink or blocking on a FIFO. An Open receipt creates no association
  until the shared parser/importer accepts the project. Save uses the existing
  serializer and an exclusive same-directory temporary file, fsync and rename;
  external fingerprints are checked before staging and before commit. This
  detects conflicts but is not a cross-process file lock. Export writes a copy.
  Filesystem errors return bounded actionable messages without unrelated paths
  or stacks. A settings failure after successful file commit reports truthful
  success plus a native-association retention warning; it never rolls back over
  a user file.
- The host creates a fresh 256-bit token and generation for each owned Go child.
  Credentials cross inherited control pipes and host-side HTTP headers only.
  The renderer knows a non-secret generation, never the token, PID or endpoint.
  No token is placed in URLs, argv, Vite configuration, browser storage or public
  endpoint files. Native requests also ignore browser API-base overrides and
  stay on the stable application route. Status/error snapshots omit private paths and stderr.
- Go authenticates every desktop HTTP method/path before CORS and handlers.
  Host must equal the actual ephemeral IPv4 loopback listener; a present Origin
  must exactly match the declared application origin. An absent Origin still
  needs the token. This denies unrelated users/processes as well as webpages;
  loopback and CORS are not authentication.
- `lib/routes.cjs` is the desktop API method/path vocabulary. New backend routes
  require an explicit native policy decision. Opaque feature IDs remain one
  decoded segment; job IDs use the real engine's identifier format. The proxy
  independently checks the current loopback address, credential and generation
  before forwarding. It never accepts a renderer destination or forwards its
  Cookie, Authorization, Origin, Host or transport token. Redirects fail closed.
- JSON, Blob and multi-request actions are generation-bound through body
  completion. RF cleanup uses an independent cancellation signal but retains
  the original action's generation; old capabilities never enter a replacement
  service. Work is not replayed automatically.

## Documents, navigation and network

The release router serves only the application entry document and bounded
`assets`/`icon` files under the real dist directory, including symlink checks.
Arbitrary/report HTML is never served as a trusted application document. CSP
allows bundled scripts, required inline Leaflet styles and explicit tile-image
origins. There is no release inline script, eval, wildcard connection or HMR
WebSocket permission. The fixed loopback Vite route and its React/HMR allowances
are local-development-only; packaged builds ignore development overrides.

The session gates requests by the owned WebContents and main frame. Direct
renderer loopback/file/foreign network requests, frames and objects are denied;
only approved tile origins can supply remote images. Chromium can create a
`srcdoc` frame without a network navigation: it inherits the strict script CSP,
has no preload, and cannot fetch scripts/API/assets through the main frame's
session authority. Untrusted HTML is never inserted in the application's DOM.

During only the host's initial `loadURL(app://atom/)`, the same owned main frame
may fetch fixed `assets/<name>.js` scripts and `assets/<name>.css` styles with
GET while both native document URLs are empty/about:blank. Chromium can issue
these requests before committing the app document. The host clears this private
pending-navigation state when that load settles. Queries, fragments, nested
paths, API/other resource types and unassociated/foreign frames remain denied
in this state. IPC still independently requires the committed trusted document;
loading bootstrap code grants no native or private-API authority.

Native navigation handlers deny replacement, redirects, subframes, webviews
and new windows, while `navigateOnDragDrop` is disabled. Only the trusted main
document can offer HTTPS links to the system browser. A report or foreign
WebContents cannot turn navigation into `shell.openExternal`. All permission
requests/checks are denied.

`lib/report-surface.cjs` renders supplied HTML through a unique in-memory route
in a separate nonpersistent session. It has JavaScript disabled, a sandbox CSP,
no preload, opener, app protocol, storage authority or network allowance.
Only embedded data images/fonts and inline styling are available. Navigation,
downloads and permissions are denied. Input is bounded to the existing 64 MiB
artifact ceiling, loading is bounded, and closing removes its HTML handler.
This is the security foundation for #156, not an exposed Print/PDF action or a
claim of report pagination parity. The old shared popup path remains blocked;
retained bytes stay unchanged in their existing repository.

## Evidence

| Boundary | Checks |
| --- | --- |
| Routes/assets/IPC/session/CSP/destinations | `npm test --prefix desktop`; Go route-registration coverage plus traversal, symlink, origin, frame and destination cases. |
| Actual private API | `npm run test:runtime --prefix desktop`; all-method status/meta/API authentication, raw Host rebinding, token/Origin failures, credential rotation, private snapshots/argv, actual experiment create/read/cancel. CI also runs an unauthenticated request as OS user `nobody`. |
| Actual renderer/engine | `npm run test:native --prefix desktop`; real Sector/network Results, production and Vite-only startup, stale work/recovery, imported HTML-shaped project text, stored HTML through the shared artifact repository, script/frame/fetch/popup/top-level restrictions, native redirect and Chromium drag input, foreign preload denial and scriptless isolated reports. |
| Shared browser behavior | Frontend lint/Vitest/Playwright, normalized Run snapshots and unchanged Go tests remain in Quality CI. No Go transport/RF implementation is changed by this security batch. |

CI retains screenshots and `smoke.json`, `lifecycle.json`, `security.json` for
each native target. The drag test exercises Chromium input, not a physical OS
drag session. Browser file inputs and retained-byte storage are exercised;
native project/report dialogs remain their own work packages.

The issue referenced PR #63 as open; it was closed without merging on
2026-11-06. This work neither changes nor merges it and does not impose HTTPS
on the private authenticated loopback or existing local browser development.
Data redistribution, signing and clean-machine packaging are separate gates in
the issue plan. Native provider access now uses the policy-constrained OSM
fallback described below; Stadia authentication-error tiles never established
production basemap permission.

The implementation follows Electron's
[security checklist](https://www.electronjs.org/docs/latest/tutorial/security),
[native navigation events](https://www.electronjs.org/docs/latest/api/web-contents)
and [session request API](https://www.electronjs.org/docs/latest/api/web-request).


## Report exports and Print/PDF

Two exact-main-document IPC operations accept bounded typed byte arrays, known
formats/modes, a filename hint and SHA-256. Paths never come from the renderer.
The host verifies the original bytes before native dialogs. Retained output is
not regenerated after a failure. The common binary writer stages private
exclusive siblings, checks destination conflicts twice and atomically commits;
the project wrapper retains its independent 16 MiB UTF-8 contract. Native report
exports have a 64 MiB whole-file limit.

Print/PDF passes only validated HTML into the existing scriptless, sandboxed,
nonpersistent report surface with no preload/opener/network/native bridge. The
host owns the Print/PDF call and tears the surface down afterward. PDF has a
bounded rendering deadline; visible native Print remains explicitly cancellable.
Untrusted filename hints are stripped of path/control/bidirectional separators
and constrained to the requested format. No report content receives arbitrary
file paths, general IPC, API credentials or main-window navigation authority.

## Dataset registration and native maps

Only exact-main-document typed dataset operations may select/register/activate a
pack. Source paths come from a native directory/manifest chooser; renderer
requests carry opaque short-lived tickets, fixed modes or existing IDs. The host
streams bounded declared regular files, rejects traversal/symlink escapes,
checks hashes/stability and invokes the owned binary's complete canonical Go
validator without a listener or credentials. Cancellation reaps that validator.
Managed copies use private staging, complete revalidation and atomic directory
publication before settings registration. Original sources are never changed.

A disposable private 0600 root/manifest-hash registry reaches the Go process
only in inherited-pipe desktop mode. Existing browser/headless discovery is
unchanged. Desktop renderer HTTP cannot bypass the typed activation transaction
through `/api/datasets/switch`. References and managed copies revalidate on
activation/start; changed or missing references require explicit repair. A
failed load never commits a replacement snapshot, and canceled request contexts
are checked before Go's switch commit. No filesystem watcher or RF retry is
added. Keep referenced files immutable while active; existing shared file-serving
semantics are unchanged. Native busy/Quit checks include dataset operations.
Legacy schema-1 metadata survives without implicit approval: it is displayed as
unverified, excluded from the runtime root file and cannot activate until an
explicit native chooser/validation transaction replaces that record.

The native session permits only valid HTTPS OSM raster tile image coordinates
in addition to owned app/data resources. Stadia's unconfigured origin is removed
from native CSP/network authority. The normal HTTP cache and distinct
`A.T.O.M/<version> (+https://github.com/Berk-Unsal/atom)` User-Agent remain; no
provider key, localhost identity or forged Referer is introduced. Attributed
offline feedback retains RF overlays and an explicit Retry action. Automated
native navigation blocks public OSM DNS from startup. The separate bounded
online qualification allows one fixed tile URL and checks real cache reuse;
there is no pan/zoom bot, area prefetch or offline tile distribution.

The pending exact-hash [data review](../docs/desktop-data-redistribution-review.md)
is not a redistribution approval. Native validation establishes pack integrity,
not source rights. Public packaging retains that maintainer gate.

## Diagnostic records

The host persists only a fixed structured lifecycle schema. Native log events
never serialize raw exception messages, stderr, request URLs/bodies, projects,
reports, tokens or absolute user paths. Version/commit, platform/architecture,
generation, readiness flags, known failure codes and bounded counters are
allowlisted. Debug source builds add byte counts, not arbitrary message text.
Private in-memory stderr capture remains bounded and is never persisted or sent
to the renderer. The Open Logs action accepts no renderer path or IPC request;
it opens only the logger's actual current private directory. Rotation and
fallback reject symlinks, hardlinks, nonregular files and unsafe permissions.
The app never uploads logs or implicitly resets a failed storage directory.
