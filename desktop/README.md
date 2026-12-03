# Local desktop host

This is the local Electron host developed through #149–#157. It launches the existing
`frontend-react` build and `backend-go` API. The D01 qualification selected
Electron 44.7.0; this host pins the supported 44.11.6 runtime, retaining the
[compromised-certificate mitigation](https://github.com/advisories/GHSA-jr5w-w6x2-84p9)
and the [custom-scheme Worker interception fix](https://github.com/electron/electron/releases/tag/v44.11.5).
The native regression observes the production request predicate receiving
and rejecting an unassociated Worker request. [Runtime qualification](../docs/desktop-runtime-qualification.md)
keeps the earlier runtime proofs and fresh verification separate.
Native smoke also gates the initial app navigation behind a real blank document
to verify fixed-asset loading without native authority. The same existing file
must then be refused to a Worker after navigation settles. Fixture assets and
navigation gates stay outside public bundles.
Native qualification of this production host is additive; the disposable host in
`spike/` remains historical evidence and is not imported by this host.

From a clone with Git LFS data, Node 24 and the Go version in `backend-go/go.mod`:

```sh
npm ci --prefix frontend-react
npm ci --prefix desktop
npm run build --prefix desktop
npm start --prefix desktop
```

The build stages generated assets, the shared Go API executable, the local dataset
pack, the existing icon and root VERSION/build identity under `desktop/build`.
It does not create an installer, sign a binary or publish a dataset. The app
does not require the developer's current working directory when launched.
Development tooling itself still needs Node/Go. Packaged installation is later
work; Ubuntu's Electron sandbox policy must be configured by #161 before claiming
ordinary clean-machine installation. Do not disable the sandbox to bypass it.

The only window is resizable. Closing it quits the app and drains its owned
backend; a second launch focuses the existing window. Standard Edit/View/Window
menus and platform shortcuts work. About identifies root VERSION, commit,
Electron, OS and architecture. Local unsigned launches use `A.T.O.M-local` under
the native configuration/Application Support directory, separate from the release profile.
Window geometry is bounded to available displays and recovered from a corrupt
state file. Failed layout writes are reported. `ATOM_DESKTOP_TEST_PROFILE` selects an isolated absolute
profile for local native tests; packaged builds ignore that override.

React's `src/platform/index.js` selects browser or native capabilities. The
sandboxed preload exposes typed `getInfo()`, `openExternal(httpsURL)` and read-only
runtime snapshots/change notifications through an exact-main-frame checked
bridge. Runtime snapshots separate listener, dataset and loaded-renderer
readiness without exposing the PID, port, token or stderr. Typed project-file methods expose only dialog-approved file display paths and opaque receipts; native report methods expose only bounded Save and Print/PDF operations. Native dependencies remain outside the headless Go and
browser build graphs. API calls continue through the shared HTTP client and a
stable `app://atom` route; host-only per-launch credentials travel to the owned
dynamic-loopback child over inherited pipes. A non-secret client header prevents
passive asset requests from becoming API calls. Imported report HTML never gets
native capabilities. The host-only isolated report surface uses a separate temporary session, disabled scripts, no preload/opener/network and a bounded in-memory HTML route; the report integration connects user-approved Save/Print/PDF actions to it. See [the security boundary](SECURITY.md).

The host's initial app navigation permits the same owned main frame to GET
fixed bundled JS/CSS before its document commits. That private allowance ends
when the load settles; API and native-capability checks still require the
trusted document. Hosted qualification of this initial-asset fix is recorded
separately in the [runtime work record](../docs/desktop-runtime-qualification.md).

Choose **Help → Restart planning service…** for explicit recovery after a crash
or when restarting an active service. Cancel leaves the current process alone.
Confirm cancels in-flight work, drains/reaps the owned child within the existing
30-second ceiling and starts one replacement with a new credential and runtime
generation. Projects and completed Results stay in the window. Calculations are
not replayed. Closing the app wins any pending recovery and prevents a new child.

The shared HTTP client binds a user action to its original generation, checks
JSON/Blob bodies after consumption and rechecks the host before returning.
Late data and old workflow follow-ups cannot enter a replacement runtime. A late
Run-history database write remains historical without replacing the association
for a newer action, workspace or runtime. Domain serializers and RF outputs are
unchanged.

For development, install the same dependencies, then use one command:

```sh
scripts/desktop-dev.sh
# Optional isolated profile (private user-owned directory):
scripts/desktop-dev.sh --profile /absolute/path/to/atom-dev-profile
```

This starts the existing React/Vite source at `127.0.0.1:5173`, stages only the
manifest-declared pack and Go resources in a private temporary directory, and
opens the sandboxed app at `app://atom`. No frontend `dist`, installer, signing
credential or second React application is required. An occupied Vite port fails
before compiling; the command never takes over another server. Direct Vite HTTP
API/status requests return 403; the app's host injects credentials on the private
Go route. Ordinary browser Vite proxies remain unchanged outside desktop mode.

The first Go/toolchain build and dataset validation can be cold. Once the command
prints `ready`, JSX/CSS changes use Vite HMR without Go or packaging work. A Go
source/module edit, including `backend-go/raytracer`, compiles a candidate before
atomically replacing the runtime executable and requesting a generation change.
After a successful initial launch, failed compilation keeps the last good service. Superseded candidates are
removed rather than installed. A main/preload/host-library edit is syntax-checked
before the host drains and relaunches. Failed shell syntax keeps the last good
host too. In-flight calculations are cancelled safely and never replayed.
Changes during initial Go startup are remembered and applied before final ready.

Ctrl-C closes watchers, aborts owned compiler groups, drains the owned app/Go
child, closes Vite and removes temporary resources. The dev profile is retained
for the next session. It is separate from release, ordinary local-build and test
profiles: `~/Library/Application Support/A.T.O.M-dev` on macOS, or
`${XDG_DATA_HOME:-~/.local/share}/atom-dev/profile` on Linux (relative XDG overrides
are ignored). Existing profile directories must be user-owned and 0700. No
browser or release profile is migrated or reset. The release-storage test below qualifies an unpacked app separately from
installer/signing and clean-machine support.

Build identity is captured from root VERSION and commit when the command starts.
Changing VERSION stops the command with a restart instruction; restart after a
commit to refresh its identity. Changes to supervisor/build tooling itself also
require restarting the command. Developer inspection is used only by the private
test observer; the normal command opens no debugging listener or public control
endpoint. Packaged builds ignore dev resource/profile/control overrides.

Command modes:

| Command | Purpose |
| --- | --- |
| `scripts/desktop-dev.sh` | Source UI, HMR and supervised Go/shell edits; no dist needed. |
| `scripts/desktop-build.sh` | Unsigned local shared resources, including the production frontend dist. |
| `scripts/desktop-test.sh` | Host unit/contract checks. |
| `scripts/desktop-test.sh --runtime` | Real-Go transport/lifecycle cases after a local build. |
| `scripts/desktop-test.sh --native` | Production/Vite/security engine checks after a local build. |
| `scripts/desktop-test.sh --dev-loop` | Isolated-source development-loop qualification and timing; no staged dist. |
| `scripts/desktop-test.sh --storage` | Real unpacked-app persistence and recovery qualification. |
| `scripts/desktop-test.sh --project-files` | Native file workflow and focused keyboard qualification. |
| `scripts/desktop-test.sh --reports` | Exact native export bytes, isolated Print/PDF, reference pagination and normal report controls. |

Packaging is a separate #159/#161 work package; none of these commands produces
or publishes an installer. Web `npm run dev`, Go tests and Docker commands remain
independent. The dev CSP adds only the React preamble and fixed-loopback HMR
socket; these permissions are absent from release CSP.

Checks:

```sh
npm test --prefix desktop
npm run test:runtime --prefix desktop
npm run test:native --prefix desktop
npm run test:lifecycle-system-launch --prefix desktop # macOS SDK second launch through AppKit
npm run test:dev-loop --prefix desktop
npm test --prefix frontend-react
npm run lint --prefix frontend-react
```

The native smoke requires a graphical session and a preceding local build. It
uses an isolated temporary profile, retains a screenshot under
`desktop/test-results`, and checks real renderer/HTTP/host/process behavior.
It covers production and Vite-only startup, real Sector/network Results,
single-instance focus, explicit restart/cancellation, state retention, crash
recovery, abrupt host death, same-profile relaunch and a usable missing-sidecar
window. Runtime integration tests also reserve 8080,
verify bad binary/pack rejection, check credential/generation/port rotation and
parent-EOF listener cleanup. Tests use only their owned child PIDs and isolated
profiles/resources. Native dialog confirmation is stubbed for menu automation;
the project-file suite below separately exercises the approved-file workflow.

The additional macOS system-launch lifecycle uses public `NSWorkspace` to open
a distinct second instance of this checkout's SDK with the same private profile.
It checks that the second process exits and the original window, child and
generation survive with actual focus within the existing five-second limit.
The default direct-executable lifecycle test remains in place, with separate
receipts for both modes. The helper filters its environment, requires the exact
owned SDK/workspace/profile and never changes production activation logic,
personal settings or accessibility permissions. ARM qualification runs in
Quality; Intel qualification runs in the package matrix. The test helper is
excluded from production bundles.

`NSWorkspace` reports observed process termination, not an exit status. The
default direct-launch test retains its separate exit-code-zero assertion.

These checks do not qualify production packaging, RF accuracy or native print actions. The security suite adds hostile origins, main/subframe navigation, popups, redirects, Chromium drag events, imported project text, stored report bytes and the isolated report surface; CI also requests the private API as another OS user without a token. Follow
`docs/active-issues-goal-plan.md` for the remaining issue acceptance gates.

The original shell foundation exposed Stadia authentication-error tiles from
the desktop origin. The native target now selects the attributed OSM fallback
described below; browser provider deployments retain their own authorization.
Data redistribution and public installation/signing remain separate gates.

The bridge and protocol follow Electron's
[security guidance](https://www.electronjs.org/docs/latest/tutorial/security)
and [session-specific protocol rules](https://www.electronjs.org/docs/latest/api/protocol).

The development-loop suite copies the tracked frontend/host/backend source into
a temporary Git fixture and shares installed dependencies/read-only input data.
It edits visible JSX and CSS (20 warmed samples each), never the working tree;
checks no Go build or host reload during HMR; and asserts p95 <=1 s, a warm Go
edit <=5 s and a shell edit <=10 s. It also verifies compilation failures, old
generation rejection, retained dev workspace on relaunch, startup cancellation
and occupied-port handling. Raw samples/reference hardware and an HMR screenshot
are retained as `dev-loop.json` and `dev-loop-hmr.png`. Native CI runs it on both
macOS and Ubuntu X11; timing evidence is scoped to the recorded hardware.

See the dated [development-loop qualification](../docs/desktop-dev-loop-qualification.md) for frozen local source, raw measurements and platform scope.

Development sidecars omit DWARF debug sections to reduce warm linking time. The
production build keeps its existing flags; use the standalone Go commands for
debugger sessions. Desktop Vite waits 50 ms for completed editor writes so a
Linux truncation notification cannot publish an incomplete stylesheet.
The supervisor supplies its captured VERSION/commit explicitly and disables
Go's redundant VCS subprocess probes for these development builds. The private
startup identity checks still require that exact version and commit.

## Native storage and recovery

The release host fixes both Electron `userData` and `sessionData` before ready,
uses a persistent default session and serves the same `app://atom` origin after
port changes, upgrades or relocation. Existing workspace, Run History and report
artifact repositories keep their IndexedDB names, versions and domain schemas;
localStorage fallback data stays in that same durable profile. Browser storage
is never imported, cleared or reset implicitly.

| Purpose | macOS release | Linux release |
| --- | --- | --- |
| Durable data / packs | `~/Library/Application Support/A.T.O.M` / `packs` | `${XDG_DATA_HOME:-~/.local/share}/atom` / `packs` |
| Chromium profile | data directory / `webview` | data directory / `webview` |
| Host configuration | data directory / `config` | `${XDG_CONFIG_HOME:-~/.config}/atom` |
| Host state | data directory / `state` | `${XDG_STATE_HOME:-~/.local/state}/atom` |
| Disposable HTTP cache | `~/Library/Caches/A.T.O.M` | `${XDG_CACHE_HOME:-~/.cache}/atom` |
| Logs | `~/Library/Logs/A.T.O.M` | state directory / `logs` |
| Disposable runtime | private unique OS temporary directory | private unique directory below a valid `XDG_RUNTIME_DIR`, or OS temporary directory |

Only absolute XDG overrides are accepted. A cache root that contains a durable
root is rejected before use. Native-owned directories must be user-owned 0700;
shared permissions, symlink leaves and unwriteable locations fail explicitly
without chmod'ing existing directories or selecting another profile. Host files
are 0600 and the host/child umask is 077. No installed application resource is a
write target. Local/test/dev profiles contain their own native data, config,
cache, state and runtime directories; packaged applications ignore all dev/test
profile, resource, Vite and control overrides.

`settings.json` is a bounded, versioned host-only record for preferences, dataset
registry entries and recent chosen-file associations. It holds no workspace,
Run inputs, credentials or report bytes. A unique exclusive sibling write,
fsync and atomic rename preserve the previous file on disk/quota/rename failure;
interrupted siblings are not replayed. Malformed, insecure or newer settings
stop startup with a recovery dialog. Back up the file and repair the indicated
permissions/settings or free disk space, then retry. No automatic reset,
downgrade or browser migration occurs. Window geometry is separate, recoverable
state; failed layout writes are reported without resetting domain stores.

Clear only the documented cache root or Electron's HTTP cache. Do not delete the
profile, site data or IndexedDB as a cache-cleanup operation: they contain work
and retained report bytes. GPU/shader implementation caches may also exist
inside Chromium's profile; the whole profile is never disposable. Quit the app
before external cleanup. Runtime scratch can be removed after an abnormal exit;
it contains no durable workspace. User-chosen project/report destinations are
associations, never redirected to cache, runtime or autosave locations. The
project menu identifies desktop autosave as recovery storage and recommends a
portable exported file for a separate backup. See the native project-file workflow below.

Run `scripts/desktop-test.sh --storage` after the local build. The suite constructs
a disposable unpacked application with a genuinely renamed executable (native
`app.isPackaged === true`, not a property mock), an isolated HOME/XDG environment,
read-only application resources and an independent cwd. A test-only bundle calls
the existing production repository contracts in real Chromium IndexedDB. It
checks workspace/Run History/artifact hashes and bytes plus localStorage across
relaunch, actual sidecar port changes, HTTP-cache eviction, resource relocation
and an explicit test-version Go/host upgrade. It retains native settings,
registry/recent associations and packs, and verifies private permissions.
macOS relocates the entire `.app`; Ubuntu relocates Resources while retaining
the exact AppArmor-qualified executable path. Installer, signing, arbitrary
Linux executable relocation and clean-machine qualification remain #159–#162.


## Native project files

File → Open Project, Save Project, Save Project As and Export Project Copy use
the same controller as the project menu. Cmd/Ctrl+O, Cmd/Ctrl+S,
Cmd/Ctrl+Shift+S and Cmd/Ctrl+Shift+E invoke those operations. Save captures the
current working inputs before the recovery timer fires; it creates no Version
and runs no RF request. Save Version continues to create a planning Version.

Open uses the existing shared importer, including schema 1/2 compatibility,
16 MiB file and expanded/structural limits, lineage and stale-result rules.
Rejected or cancelled Open leaves the active workspace and result in place.
An accepted import gets its own associated source path; normalization may make
it dirty until saved as schema 3. Save As changes that project's association
only after its write commits. Export writes an independent copy and keeps the
association. Unassociated projects use a Save dialog. Associations survive
relaunch as host metadata; the domain workspace stays in its existing repository.

Only native dialogs approve paths. The renderer cannot submit arbitrary file
paths or call generic filesystem APIs. Writes use an exclusive temporary sibling,
fsync and atomic rename, preserving the old file on precommit failure. A content
and identity fingerprint detects external edits before replacement; a conflict
asks the user to reopen or choose Save As. This is conflict detection, not an
exclusive cross-process file lock. Symlink leaves and nonregular files are
rejected. If bytes commit but association settings fail, the UI reports success
with a warning and retains the chosen path.

File status compares the exact shared serialized snapshot by SHA-256, marking
pending working inputs dirty immediately. Quit with dirty associated files
offers Keep Editing, Quit with Recovery, or Save Files and Quit. Cancellation,
failed writes and new edits keep the app open. Recovery-only projects retain
their existing autosave behavior. A portable project does not guarantee a full
copy of independent Run History or retained report artifact bytes; use explicit
report/review exports for those records.

Reproduce with a local build and `scripts/desktop-test.sh --project-files`. The
suite runs the real sandboxed renderer, shared parser/serializer, IPC, filesystem
and Go sidecar in private temporary directories. Dialog choices are automated
through stubbed Electron dialog responses; this does not qualify OS chooser UI.
The default suite requires actual window focus and injects native Electron key
events to verify Save. `node desktop/test/project-files.mjs --menu-only` is an
explicitly narrower local diagnostic when the session cannot activate windows;
it records keyboard qualification as false. CI never uses that option.


## Native reports and review packages

Review → Report offers Save PDF and Print in the desktop app. Markdown, retained
report Download and Review package use native Save dialogs. HTML/Markdown/SVG
exports retain their existing shared bytes; review ZIPs keep the existing shared
manifest/self-check. Save PDF and Print use the same shared report HTML, including
its source/generator identity, timestamps, quantities and lineage. A retained
HTML print uses its original verified bytes, without rebuilding it with current
generator metadata. Source data is never recomputed by an export.

Save verifies SHA-256 and size before asking for a destination, then uses the
same conflict-checked atomic binary writer as project files. File hints are
treated as untrusted names, not renderer-approved paths. Cancel and precommit
failures preserve the previous destination and retained artifacts. Native
exports are bounded at 64 MiB per file; larger output is refused as a whole,
with existing evidence retained. No automatic trimming, regeneration or second
chooser occurs after failure. A pending report operation disables duplicate
report exports and keeps Quit from abandoning a native operation. Save Version
and the project-file 16 MiB/UTF-8/structural limits remain separate.

PDF uses Electron's own print engine in A4 portrait with backgrounds, shared
print CSS, selectable text, PDF tags and an outline. Rendering has a 30-second
deadline; its hidden surface is destroyed afterward. PDF tags are experimental
Electron output and are not a PDF/UA compliance claim. Native Print uses the
normal system print dialog, not silent/default-printer submission. Its visible
isolated preview can be closed to cancel. No printer or external browser/tool
is required for Save PDF.

The report surface has no JavaScript, preload, opener or native bindings. It
uses a temporary nonpersistent session with no network or privileged app access.
Stored/imported HTML is treated as untrusted. Embedded data images/fonts may
render; unavailable remote content stays blocked. The privileged app window is
never replaced with report content, and the print operation receives no generic
filesystem authority.

Run `scripts/desktop-test.sh --reports` after a local build. The native suite
compares fixed shared HTML/Markdown/SVG bytes and hashes, renders five existing
report fixtures (including optimized, heterogeneous and long-identity/appendix
cases) plus hostile HTML, and verifies A4, text bounds, complete labels, Turkish
characters, source details and pagination. It also uses the normal app controls
to save a real retained Markdown report, PDF and manifest-verified review ZIP
after one explicit real-engine Run, with no export-triggered RF request. An
actual unwritable destination preserves previous bytes and the original retained
artifact/timestamp without a second dialog. Screenshots cover 1440 and 800 pixels.

Dialog choices and the native Print callback are automated. Save PDF itself
uses the real native engine; physical printers and OS dialog appearance are not
qualified by callback automation. The accepted framework decision in #148 uses
Electron, so this matrix targets its macOS/Ubuntu engines, not the superseded
Wails/WebKit assumption in the original issue. Public installation/signing and
full platform qualification retain #158–#162 gates.

Native APIs: [Electron print/PDF](https://www.electronjs.org/docs/latest/api/web-contents#contentsprinttopdfoptions)
and [Save dialogs](https://www.electronjs.org/docs/latest/api/dialog#dialogshowsavedialogwindow-options).

## Dataset packs and native maps

Use Data → Add Dataset Pack to select a folder, or Data → Add Dataset Manifest
to select its `manifest.json`. Review the pack identity, sources, licenses,
declared byte size and hashes before registering. Copy into A.T.O.M is the
default: only declared files enter a private stage, complete canonical Go
validation runs again, then the stage is atomically installed and registered.
The source folder stays unchanged. Advanced reference-in-place avoids a durable
copy; keep that folder/drive available and immutable while in use. Validation
on activation/start rejects changed contents. To locate a moved reference,
choose the identical pack at its new folder and register the reference again.
Older schema-1 registry metadata remains visible as unverified and is preserved
without becoming an approved root. Choose Validate folder to review and validate
it explicitly; existing recovery stores are not reset or silently migrated.

Data → Manage Dataset Packs activates a registered ID through existing Go
validation/atomic switching and saves the startup selection. A missing startup
reference keeps native Data controls and the shared UI available for explicit
recovery. No terminal/environment/Docker change or silent fallback is needed.
The original project's dataset ID/version/hashes stay bound; its retained
inventory can remain visible with the existing mismatch indicator. Activation
clears current Results and never runs RF or migrates project/report provenance.

Chooser/validation/copy cancellation preserves the active pack and removes
incomplete staging. Native file, report and dataset operations share a busy/Quit
gate. Activation's atomic commit is not represented as cancelable rollback.
Settings/runtime-registry failures after a completed operation explicitly report
what was registered or active; repair permissions/disk space and retry/restart
as directed. A complete orphan after a later settings failure is not implicitly
activated or deleted. Native limits are 1 MiB manifest, 2 GiB per layer, 4 GiB
total and five minutes per canonical validation process; existing shared format
and RF validation remain unchanged.

Native light/dark maps use attributed OSM Standard with an identifying
`A.T.O.M/<version>` User-Agent, normal HTTP caching and explicit offline Retry.
Unconfigured Stadia choices are unavailable to the native target. Browser
provider defaults/authentication stay unchanged. The public OSM service is
best-effort; RF overlays remain available during denied/offline tiles. There is
no area prefetch or offline map distribution. See the current official
[OSMF policy](https://operations.osmfoundation.org/policies/tiles/) and
[Stadia desktop authentication guidance](https://docs.stadiamaps.com/authentication/).

Run `scripts/desktop-test.sh --datasets` after a local build. Routine native and
development-loop tests block public OSM from process startup; they use failed or
synthetic tiles, not automated upstream map navigation. The explicit
`node desktop/test/provider-probe.mjs` is a bounded online qualification of one
fixed tile and normal native cache reuse after relaunch, excluded from CI.
[Qualification and limits](../docs/desktop-datasets-qualification.md) cover real
Go/filesystem/relaunch behavior and the automation scope.

The unchanged default bundle contains approximately 111.50 MiB of declared
data. Its reproducible source audit and exact-hash pending approval record are
in the [redistribution review](../docs/desktop-data-redistribution-review.md) and
`desktop/data-redistribution.json`. Local builds are not public packaged-data
approval; public distribution remains gated on that maintainer review.

## Local logs and diagnostics

Help → Open Logs opens the actual current native log directory in the system
file manager. Logs remain local; the application never uploads support data.
Host and backend lifecycle records are separate JSONL files (`host.log` and
`backend.log`), each capped at 5 MiB with at most five files per component
(active plus `.1.log` through `.4.log`). Rotation preserves newest records.
Directories are private 0700 and files 0600; symlinks, hardlinks, shared modes
and nonregular files are rejected without repairing or overwriting them.

If the request guard rejects a bundled script/style, the host records at most
ten `renderer-request-blocked` events per process with boolean document/frame
ownership facts, including whether the host's initial navigation is pending and
whether documents are still empty/about:blank. These contain no URL, filename, request content or frame IDs;
the guard decision is unchanged. This helps diagnose blank startup without
retrying navigation or relaxing the request boundary.

If the configured log directory cannot be used, the logger makes one private
`atom-support-logs-*` directory in the OS temporary directory. Open Logs selects
that fallback, even if logging switches after launch. It is retained for manual
inspection; the OS may clean it later. A second sink failure disables logging
without stopping the planning service. Open Logs reports unavailable logging
or file-manager failure with bounded repair guidance. No domain workspace is
placed in the fallback and no profile is reset.

Records include UTC time, level, product version, build commit, platform,
architecture, runtime generation and allowlisted readiness/failure codes. They
exclude raw stderr/stdout, stack traces, absolute user paths, URLs, credentials
and project/report/request bodies. Packaged builds use info/error events;
unpackaged source builds additionally record a debug stderr byte-count summary
on child close. Debug never enables raw content capture. This deliberately
prioritizes predictable disclosure over arbitrary terminal-message detail.
Native startup errors also show fixed reason codes and repair guidance rather
than raw filesystem exceptions. User-selected file display paths remain part
of the dedicated project-file UX, not diagnostic records.

Startup failure offers Open Logs, Retry and Quit. Retry explicitly relaunches
the app after repair. A crashed renderer offers Reload Workspace, Open Logs or
Quit; reload restores recovery autosave, so unsaved in-memory edits may be lost.
A child crash retains the existing Help → Restart planning service recovery.
None of these actions automatically repeats a calculation. Log permission,
rotation, full-disk/quota and fallback failures have deterministic unit tests.
`--diagnostics` also exercises real child/renderer crashes, an actual unwritable
log directory, missing executable, invalid dataset and startup resource failure
in disposable native profiles. Native dialog choices and the file-manager call
are automated; OS file-manager UI and installed support remain separate gates.
