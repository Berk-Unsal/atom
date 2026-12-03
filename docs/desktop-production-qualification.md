# Production desktop qualification work record

Scope: #158, integrated production Electron host after #149–#157. This work is in progress. Accepted Electron supersedes the roadmap's original Wails/WebKit native-engine assumptions; a WebKit browser subset remains an early warning, not evidence for a supported native WebKit target. No public desktop support, redistribution or signing approval is implied.

## Measurement protocol

`npm run build --prefix desktop` stages the exact committed UI and Go executable. `npm run test:startup-budget --prefix desktop` requires a clean checkout and matching resource build identity. It records 20 paired fresh-profile launches and same-profile process relaunches, actual sidecar lifecycle timestamps from the existing redacted log, and launch-to-enabled-Run-Sector time. Filesystem/OS caches are uncontrolled: fresh profile/process is not a cold disk claim. No global cache purge is performed.

The same complete host/UI/binary is measured after 60 seconds idle with the full unchanged default pack and the canonical tiny sample pack. Every descendant host, renderer, GPU, utility and owned Go process appears in the process-tree record. Aggregate RSS sums shared pages; Linux PSS is additionally recorded when readable. Full-minus-sample is an observed whole-tree difference, not an isolated allocator measurement. Private temporary test profiles/resources are removed and owned processes must exit.

The original launch/readiness and 500 MiB aggregate RSS guidance remains an explicit comparator. A missed budget is recorded as `BUDGET_REVIEW_REQUIRED` and the command fails. An [evidence-backed budget review proposal](desktop-performance-budget-review.md) makes possible revisions and their resource cost concrete; none is adopted here. Map/input, deterministic RF parity/timing, actual OS surfaces, the complete platform matrix and local package size are separate required measurements. Existing functional native suites retain their narrower claims.

Routine automation blocks public OSM from process startup, retains the production sandbox and never raises production RF admission limits. Test automation uses Playwright's external Electron harness; no privileged qualification endpoint is added to release code. Public default-data packaging remains subject to the [pending exact-hash review](desktop-data-redistribution-review.md).

## Dataset allocation investigation

The pre-change full-pack snapshot was captured from clean integrated source `98c50aa`. SHA-256 of the Go JSON encoding of every ordered footprint (all tags, IDs, metadata and coordinates), tower and demand summary is `a420550cfee8b9d08c994fb3e15f4389883db206904bce75ef723ab6d2612573`: 161,784 footprints, 936,651 vertices and 451 towers. The qualification-only helper is `desktop/test/go/dataset-load.go`, built from the backend module as its header describes; it is not part of the production binary.

Reusing only temporary feature properties/coordinate decode buffers reduces allocation pressure. Fields are reset before each feature, including missing/null values; output tags and vertices retain independent ownership. Differential fixtures compare against separately decoded complete collections, and malformed/trailing JSON remains rejected. No unknown property, coordinate precision, RF scope/cap or optimizer behavior is removed. Frozen-source measurements and HTTP parity remain required before treating this as a qualified restart performance improvement.

## Retained metadata candidate — 2026-11-30

The latest full-pack heap profile identifies retained building tag maps/strings as the main allocation site. A per-load table now shares identical immutable keys/values and derived reason/confidence strings. It holds at most 4,096 strings of at most 128 bytes each, clones admitted strings to avoid retaining larger backing buffers, and is discarded after the load. A full table preserves subsequent values without caching them. Footprint tag maps remain independently mutable; no tag, coordinate, identity, field or precision is removed. There is no global cache or data-format change.

[Five alternating dirty-prototype comparisons](assets/desktop-building-strings-diagnostic.json) against clean baseline `c17555a` preserve the full canonical snapshot `a420550cfee8b9d08c994fb3e15f4389883db206904bce75ef723ab6d2612573`: 161,784 footprints, 936,651 vertices and 451 towers, including every ordered tag/metadata field and demand summary. Median post-GC live Go heap falls from 371,371,496 to 290,247,856 bytes (21.84%, about 77.37 MiB). Total allocated bytes increase by 0.12%; median load time increases from 1,761.38 to 1,819.64 ms (3.31%). This is a retained-memory improvement with an observed loading cost, not a startup-speed improvement. Two further capacity-sweep rounds retain identical snapshots; the 4,096-entry table retains less heap than the 256/1,024-entry alternatives at similar observed times.

The source-file hashes, binaries, hardware, raw samples and dirty-prototype scope are retained. Differential tests cover missing/null/Unicode/structured/high-cardinality metadata, long values, independent maps and bounded table growth. Clean-source native/RF/startup qualification is pending. These loader-only observations do not establish whole-app RSS, passing original budgets, minimum-OS, installed/signed/physical-output or data/provider approval; all original limits remain unchanged.

## Committed building-memory and system-launch qualification — 2026-11-30

[Complete source-bound receipts](assets/desktop-implementation-integration-ci.json) retain #220 head `0c12124` / execution `74d1de1` and #221 head `dd4bbbb` / execution `73d34d3` separately. All actual Mac ARM/Intel file/Print/package, Linux eleven-action native and installed X11/Wayland flows pass. Both executions complete 40 startups and 66 exact RF pairs per platform. Quality is 11/12 in each, failing only Mac warm Go at 5.182/5.311 s versus 5 s.

The later execution retains RSS 742.05/1175.34 MiB and short-simulation differences 74.94%/72.56%, plus Mac warm launch/child-data 5.747/4.748 s: original bounds still fail. Later network evaluation/optimization pass; earlier Mac evaluation 14.74% remains a recorded miss with the same Go code. Loader-only clean comparisons reduce retained heap by 21.85% with all complete snapshots equal. No budget is revised or cross-VM difference assigned to one code change. The [integration review](desktop-implementation-review.md) keeps acceptance, physical/reference-hardware and external release decisions distinct.

## Frozen local startup and memory result

Clean macOS arm64 source/resources `dc9132f9bc398b0abb6ce0de040b83a7b93dbf10` completed all 40 launches. [Raw measurements](assets/desktop-production-startup-macos.json) record the hardware and all five owned processes. Fresh-profile launch p95 is 2,278 ms; same-profile relaunch p95 is 2,259 ms. Sidecar-start-to-dataset-ready p95 is 1,921 / 1,911 ms. All four original startup/readiness comparators pass on this host, with the filesystem-cache limitation above.

After 60 seconds idle, aggregate RSS is **951.77 MiB** for the default pack and **522.67 MiB** for the sample pack; their observed difference is 429.09 MiB. The full-pack Go process is 434.39 MiB versus 17.61 MiB for the sample; host, GPU, utility and renderer remain included. The 500 MiB aggregate guidance therefore **fails**, including with this sample pack. No Electron replacement budget is approved here. RSS is not unique physical memory; macOS PSS is unavailable in this record. This is an unsigned development-host measurement, not clean-machine installed-app or Intel/Ubuntu evidence.

A prior attempt stopped after 15 launches when the page closed unexpectedly. The completed record is a new clean run after adding bounded failure-log capture to the harness. The interrupted attempt's deleted temporary profile did not retain a cause; it is not classified as an OS or product crash without evidence. Future failures retain existing redacted host/backend lifecycle records and process exit status.

`npm run test:rf-parity --prefix desktop` separately launches the same exact Go binary in ordinary loopback HTTP mode and through the production native transport. It compares entire metadata/capability and deterministic response JSON, alternates request order for warmed timing samples, closes unused workflow reservations through the normal API, and waits for the observed production budget window before real eight-Cell UI evaluate/optimize. Default RF limits, scope, search policy and precision remain unchanged. Map pan measurements use actual pointer gestures with all eight result-ray layers; event-to-second-animation-frame is an explicit presentation proxy, not an INP claim. Results and remaining criteria are pending.

## Frozen parser and development-loop result

Clean integrated source `197663935d0be2447984940ab84dbd900cf9bde3` passes the local development-loop functional and unchanged timing comparators: warm Go replacement **2,578.85 ms**, shell replacement and all 20 warmed JSX/CSS edits within their original limits. [Raw development-loop record](assets/desktop-production-dev-loop-macos.json) retains phases and hardware. This local result does not overwrite earlier prerequisite PRs' hosted timing misses.

[Five alternating full-pack baseline/candidate pairs](assets/desktop-production-dataset-load-macos.json) preserve the pre-change full snapshot exactly. Median allocated bytes fall from 1,008,044,640 to 619,010,752 (38.59%); median load time on this host falls from 1,870.92 to 1,734.64 ms (7.28%). Live post-GC Go heap is effectively unchanged at about 371.36 MB. The optimization reduces temporary allocation pressure, not the full retained dataset footprint. These small-sample local measurements do not establish hosted timing or a lower whole-app memory budget.

## Fault regressions during integration

A confirmed malformed bundled identity previously entered native status/approved roots before Go rejected the pack, so the recovery UI could receive non-text identity fields. Host metadata inspection now rejects invalid identity types, empty values and the canonical 128-byte identity bound before publishing them. Unit cases preserve settings/empty roots; a real native recovery case is added without changing the original resources.

A confirmed late Run-history completion could reattach a result after dataset activation had cleared its map. Clearing now invalidates the association sequence and pending Pareto history updates while preserving the truthful historical Run; successful dataset activation explicitly clears that association. Regressions hold/release real persistence promises, and the App dataset workflow must return to Run needed after clearing a previously successful result. Both failures were reproduced before their fixes; focused tests pass.

The first RF qualification attempt confirmed 18 exact standalone/native response comparisons (including 4G/5G/6G simulation) and completed eight-Cell UI evaluation. Its harness then failed to reopen Propagation before pressing Optimize after evaluation navigated to Results. The corrected harness explicitly opens that tool and handles response/click promises together; map/optimization acceptance requires a completed rerun. Partial results are not promoted to a complete native workflow qualification.

## Actual OS-surface driver

`node desktop/test/native-os-surfaces.mjs` launches a private profile with public tiles blocked. Its stdin commands (`save-as`, `verify-save`, `snapshot-cancel`, `verify-cancel`, `open`, `verify-open`, `prepare-report`, `print`, `verify-print-cancel`, `state`, `quit`, `finish`) open the production File/report actions without replacing native chooser/print methods. It prints the private temporary file paths for an actual OS driver to enter. Verification checks the portable project, canonical approved association and unchanged bytes/association after Cancel. Physical Print is canceled; no real printer job is authorized by this test. Actual OS evidence is pending until those surfaces are observed and the assertions complete.

The eight-Cell map harness verifies the production Canvas drawing by toggling the result rays and comparing painted pixels/hashes after its timed pointer interval. Pixel readback occurs after timing to avoid changing the renderer through frequent-read heuristics. Alternating pans return to the original view. SVG path counts are descriptive only and cannot qualify or disqualify a Canvas renderer.

## Frozen integrated RF and cross-platform results

The [completed local RF/map record](assets/desktop-production-rf-macos.json) uses clean source/resources `8be59eb525f7060b467aa90a3143f7eba14ab65b`. All 18 standalone/native response pairs match exactly, including 4G/5G/6G simulation; real eight-Cell Evaluate and Optimize each complete their eight simulation follow-ups. After the timed pan interval, toggling rays changes the actual Canvas drawing. The observed animation-frame cadence is 144.01/s and event-to-second-frame p95 is 13.30 ms on this host. These are scheduling/presentation proxies, not a physical-display frame counter or INP measurement. The standalone/native median comparisons remain explicit: simulation 13.71 / 17.40 ms (26.88% difference), network evaluation 366.00 / 370.50 ms (1.23%), optimization 6,586.17 / 6,674.35 ms (1.34%). The unchanged 5% comparator therefore fails for short simulation; no budget revision is approved here.

[Raw cross-platform results](assets/desktop-production-ci-8be59eb.json) retain Quality run `42712669586` and production qualification run `42712670128`, clean merge `d3a732aef24c45d593d3d122b07350d8b478f309` (parents `495ce01` / `8be59eb`). Native dataset/project/storage/report/diagnostic/runtime/lifecycle/security steps pass on both platforms. macOS development-loop functions and the 5 s Go target pass at 4,900.12 ms. Ubuntu records 5,378.66 ms warm Go replacement and then exposes a genuine first-build editor-write race (`expected package, found EOF`), so that development-loop suite does not pass.

Both platforms complete all 40 startup samples, but same-profile p95 exceeds the original 5 s guidance: 6,422 ms macOS / 5,173 ms Ubuntu. Fresh-profile p95 is 8,680 / 5,321 ms with uncontrolled OS file caches. Aggregate full-pack/sample idle RSS is approximately 901/441 MiB macOS and 1,254/807 MiB Ubuntu; both full-pack results exceed 500 MiB. Ubuntu completes RF/Canvas qualification with budget-review-required results. macOS completes the 18 exact RF pairs and both UI workflows, then its harness cannot find the quick ray toggle at the hosted display's compact width. The follow-up harness uses the existing Map View compact control, records actual viewport/work area, and retains failure captures. `--compact` additionally exercises a 1024×768 window locally. Hosted timing, memory and RF comparator failures remain review gates, rather than being hidden by the successful functional cases.

## Actual macOS surfaces and follow-up defects

The [actual OS-surface record](assets/desktop-native-os-surfaces-macos.json) is scoped to clean `8be59eb` on macOS product/kernel 27.2/27.2.0 arm64. CUA operated native Save As, Open and Cancel panels without replacing their methods. The UTF-8 project is valid, cancellation preserves bytes/association, and Open establishes the chosen file association. The real native Save PDF chooser writes a tagged, script-free 10-page A4 PDF. One explicit Sector request supplies its report; file/report output performs no additional RF request. Normal native Quit with Recovery closes the owned app. This is not a clean-machine install or macOS 14/Intel qualification.

Print fails before an OS Print surface can open. Read-only `lpstat -p -d` confirms no configured destination or system default. Retained report bytes remain available, and Save PDF still succeeds. No printer was installed or system setting changed; actual Print-surface qualification remains open on an environment with a configured test printer.

The physical Save test exposes a first-association dirty-status defect: identical saved/recovery serialization remains marked dirty until another edit or Run. A controlled native reproduction confirms the host still has the pre-association timestamp revision while the file contains the correct shared content hash. The controller now synchronizes the latest context after association; it does not force an old captured Save clean if inputs changed during the chooser. Unit and real-native first-Save regressions cover a fresh project before any RF or Version.

The same OS exercise exposes omitted Report Run lineage even though the Version metadata explicitly names its actual draft Run and dataset/model/request identity matches. Current-report lookup now attributes only that exact current Version's explicit source Run, without changing its immutable stored record. Regeneration uses the Report definition's recorded Version, validates every requested Run, and preserves previous bytes on unavailable or incompatible sources. Missing/foreign/unknown-project/already-differently-bound Runs and live network evaluation cannot borrow a Run. Native report qualification checks the actual source card after Run → Save Version.

Finally, initial Go validation/build now retries only when an observed source edit supersedes compiler input, discards obsolete outputs, and still surfaces a genuine current-source error. The real development-loop fixture deliberately holds an editor's partial empty file until supersession is observed, then completes the write. Approved registry label corruption is also rejected without rewriting settings; legacy metadata remains unverified and unchanged. These follow-up fixes are undergoing clean-source native/CI qualification; their unit results do not replace it.

## Follow-up regression validation

Clean source/resources `74b7361c1e7dc01b1ba6707fd3ed7c5a7b1a066e` passes local development-loop, project-file, retained-report and dataset suites. The compact 1024×768 RF fixture completes all exact response comparisons, both eight-Cell workflows and painted Canvas proof; its unchanged timing comparator still requires budget review. Host tests total 124 and frontend tests total 794, with lint clean. Existing Go vet/race validation remains applicable to the unchanged backend.

A fresh actual macOS chooser exercise on that same clean source confirms the first Save is immediately labeled Saved, passes the clean association/file assertion with the Unicode filename, and ordinary Quit exits without a false dirty prompt. No RF request occurs. The earlier physical-surface observations retain their original source and scope; Print still needs a configured test destination.

Quality run `42808110314` passes the complete Ubuntu native functional suite, including the deliberate partial-write initial-build regression. macOS development-loop functions complete but the unchanged warm Go comparator fails. Production run `42808110275` has an incomplete macOS startup attempt (three samples, then a missing Run control despite backend readiness) and an initial renderer-navigation race in the RF harness; neither is represented as a completed qualification or a pure timing miss. Retained diagnostics require investigation; existing frozen results are preserved.

## Failure observation and storage fixture follow-up

`40bb663` adds bounded failure-only native window/document snapshots, renderer errors and a screenshot for intermittent missing-Run startup failures. The 126 host tests include destroyed/stalled observation surfaces and verify that hidden windows remain hidden; diagnostics do not retry navigation, reveal windows or turn failure into a successful sample.

The later integrated package source passes both macOS architectures and installed Ubuntu X11/Wayland in #202, while its broader macOS storage test loses a directly seeded project name after reload. The fixture had written behind live application state, allowing an in-flight canonical autosave to overwrite its direct repository mutation. Clean local `9f7bce9e2004de63d1ec7c05c44acf78c38154cf` uses the real Rename UI, waits for repository persistence, and seeds only independent Run/artifact stores afterward. Its full native storage suite passes reload/cache eviction, actual port change, relocation/test-version upgrade, legacy registry preservation, private permissions and explicit recovery. This changes the fixture rather than production persistence behavior. Hosted validation is required separately.

`4c74eff` also resolves Electron 44's lazily downloaded development SDK before starting the launch clock. SDK installation is a build prerequisite, not part of launching an already-present native executable. Historical measurements retain their original samples; no timing/memory/RF comparator is changed.

## App-document RF inspection follow-up

The integrated `f7a8ee5` native storage suites pass on both platforms in Quality run `42840964038`; only the warm Go comparator fails (7.649 s macOS, 5.408 s Ubuntu against 5 s). The separate #193 Quality run `42841059600` passes all jobs on `fc1811f`, retaining its source-specific scope.

Production run `42840964208` completes all 40 startup samples per platform and Ubuntu RF functionality, with the original timing/memory failures. Its macOS RF fixture fails before reading the viewport because the initial renderer execution context is replaced during navigation. Clean local `efb3738a9d977d178be997238d56a4ec19679cae` explicitly waits for `app://atom/`, DOM readiness and the visible Run control before inspecting renderer state. All 18 exact RF comparisons, technology/metadata parity, both eight-Cell workflows and painted Canvas proof complete; original RF timing remains `BUDGET_REVIEW_REQUIRED`. [Frozen local record](assets/desktop-rf-document-macos.json) retains the full comparison and hardware scope. No RF API retry, scope/search-cap change or budget revision is introduced.

## Required warmed RF sample count

The architecture plan requires 20 warmed samples per endpoint. Historical RF runs above used one warm-up plus four timed pairs, so their timing evidence does not satisfy that sample-count requirement. The harness now performs one warm-up plus 20 timed native/standalone pairs for each of simulate, evaluate-network and optimize-network, followed by the three technology comparisons: 66 complete deterministic pairs. Each timed endpoint has ten native-first and ten standalone-first pairs, with sequential RF execution and all raw timings retained.

To stay within the unchanged production policy, the harness reads each transport's actual ordinary/follow-up remaining allowance and reset header. Unused workflow reservations are closed through the ordinary API, then their returned quota headers become the next admission observation. A request that cannot fund its root and children waits for that observed window before submission; a 429 still fails and is never retried. Pacing is outside measured request latency and recorded separately. Missing/malformed or enlarged-limit headers fail qualification. Unit regressions cover quota exhaustion, complete network funding and invalid headers. The frozen native runs below retain the 5% comparator and all other original budgets.

Clean local source/build `8536da4c9ab6098db5e8229a51feede429444300` completes all **66 exact response pairs**, metadata/technology parity, both eight-Cell workflows, painted Canvas proof and owned-process cleanup. Each endpoint has the required 20 timed pairs. The [historical frozen raw record](https://github.com/Berk-Unsal/atom/blob/39acb787f63232d4f1433f0e37aeba91de3453cb/docs/assets/desktop-rf-twenty-macos.json) includes every timing and two observed quota waits (59.987 s and 45.999 s); there are no rejected RF calls or retries. The final result is **BUDGET_REVIEW_REQUIRED**:

| Endpoint | Native median | Standalone median | Absolute relative difference |
| --- | ---: | ---: | ---: |
| simulate | 19.40 ms | 14.01 ms | 38.47% — fails 5% |
| evaluate-network | 398.85 ms | 396.17 ms | 0.68% — passes |
| optimize-network | 7394.90 ms | 7429.65 ms | 0.47% — passes |

This is an Apple M4/10 logical CPU/24 GiB local machine, rather than the declared four-core/16 GiB reference. Native frame bounds also yielded a **1440×868 content viewport**, so its map proxies do not qualify the requested 1440×900 viewport. The fixture now sets and asserts the actual content size (1440×900 normally, 1024×768 for explicit compact scope), and Ubuntu's virtual display has room for that content plus native chrome.

The corrected [local raw record](assets/desktop-rf-twenty-macos.json), clean source/build `39acb787f63232d4f1433f0e37aeba91de3453cb`, again completes all 66 exact pairs, metadata/technology parity, both eight-Cell workflows, painted Canvas and cleanup, now at the asserted **1440×900 content viewport**. Its native/standalone medians are 18.85/13.49 ms (simulate, 39.76% difference), 398.30/399.42 ms (evaluate-network, 0.28%) and 7603.90/7653.62 ms (optimize-network, 0.65%). The short-simulation comparator still fails. Animation-frame cadence is 137.80/s and event-to-second-frame p95 is 12.30 ms; these retain their scheduling/presentation-proxy scope. This local host does not establish the declared reference hardware or physical-display acceptance.

[Hosted run 42891428154](https://github.com/Berk-Unsal/atom/actions/runs/42891428154), execution `22bacfc9cd109fe5688311511e2bbc3554577184` from head `8536da4`, also completes all 66 exact RF pairs, 20 timed pairs per endpoint, both UI workflows and 40 startup samples on each platform. [Raw hosted measurements](assets/desktop-rf-twenty-ci.json) retain every sample and original timing/memory failures. Both targets pass cold launch/readiness, but miss warm launch/readiness and 500 MiB aggregate idle RSS. Network evaluation/optimization RF medians stay within 5%; short simulation fails. The old content viewports are 1280×873 Ubuntu and 1024×653 macOS, so these historical map results do not satisfy 1440×900. Corrected-viewport hosted verification remains separate. No performance comparator changes.

## Hosted macOS display preparation

The macOS job in corrected-viewport run `43000567737` fails the size wait before any RF pair; it is not a timing-only failure or a completed qualification. The hosted display cannot accommodate the requested content size in its initial configuration. A test-only Swift helper now records advertised display modes and visible geometry, selects an advertised mode with room for native chrome, and applies it for the disposable login session using Apple's [display configuration API](https://developer.apple.com/documentation/coregraphics/cgcompletedisplayconfiguration(_:_:)). It does not save permanent preferences. If the runner advertises no adequate mode, it records that limitation and fails; the viewport requirement is preserved. No personal-machine display changes are permitted. Local typechecking and a read-only `--observe-only` query validate the helper; actual hosted configuration remains pending. RF failure diagnostics also retain the observed viewport/work area and bounded native window/document state.

Run `43003801102`, execution `3e4e7653d8f84f9ec39f572a8d0d306ac64ad70b` from `7d71017`, successfully switches the hosted Mac to an advertised 1600×1200 mode. Electron observes a 1600×1102 work area and the required 1440×900 content viewport; both macOS and Ubuntu finish all 66 exact pairs and both eight-Cell workflows. The helper itself falsely reports insufficient geometry because the short-lived CLI's `NSScreen` visible frame remains cached at its previous 1024×681 size. Its verdict now uses live CoreGraphics display bounds while retaining the cached AppKit query as a diagnostic. The viewport assertion is unchanged. macOS startup measurements were skipped after that failed preparation step, so the corrected helper still requires a new hosted run before claiming a complete startup/RF qualification on that source.

## Completed hosted content-viewport qualification

[Run 43008763732](https://github.com/Berk-Unsal/atom/actions/runs/43008763732), exact execution `cae198843413d95742d25d7d8d905f2880f73bc3` from head `f22bd2e`, completes all 66 exact deterministic pairs, metadata/technology parity, both eight-Cell workflows, painted Canvas and cleanup on both platforms at the asserted 1440×900 content viewport. Both targets also complete 20 fresh-profile launches plus 20 same-profile relaunches. The Mac display helper passes using live 1600×1200 CoreGraphics bounds; Electron observes a 1600×1102 work area. [The complete raw record](assets/desktop-rf-viewport-ci.json) retains all samples and display diagnostics. This source predates the separate Go security update.

| Original comparator | macOS hosted | Ubuntu hosted |
| --- | ---: | ---: |
| Fresh-profile launch p95 / 10 s | 6.163 s — passes | 5.160 s — passes |
| Same-profile launch p95 / 5 s | 5.828 s — fails | 5.121 s — fails |
| Fresh-profile child + data p95 / 8 s | 5.125 s — passes | 4.587 s — passes |
| Same-profile child + data p95 / 4 s | 4.853 s — fails | 4.582 s — fails |
| Full-pack aggregate idle RSS / 500 MiB | 854.31 MiB — fails | 1239.56 MiB — fails |
| Simulate relative median difference / 5% | 66.54% — fails | 67.81% — fails |
| Evaluate-network relative median difference / 5% | 5.41% — fails | 0.36% — passes |
| Optimize-network relative median difference / 5% | 3.05% — passes | 0.29% — passes |

The Mac evaluation result now also misses 5%; historical passing evaluation measurements do not supersede it. Full/sample aggregate RSS is 854.31/441.77 MiB on macOS and 1239.56/802.61 MiB on Ubuntu; Linux full-pack PSS is 825.45 MiB. Map animation-frame cadence is 58.37/s and 59.00/s; event-to-second-frame p95 is 33.40/46.50 ms. These remain scheduling/presentation proxies, not physical frame or INP claims. The virtual M1 has three CPUs/7 GiB and Ubuntu four CPUs/about 16 GiB; clean minimum-OS/reference-hardware acceptance remains separate. No comparator is changed and both results remain `BUDGET_REVIEW_REQUIRED`.

## Completed qualification after the Go security update

[Run 43012720168](https://github.com/Berk-Unsal/atom/actions/runs/43012720168), execution `27e86bd8024cc5a6e86a5d22cfadf935cfcaa0e6` from integrated head `f35cd95`, repeats the full fixture with Go 1.26.11, patched dependencies and legacy Project fixes. Both targets complete 66 exact comparisons, 20 timed pairs per endpoint, both eight-Cell workflows and 40 startup samples at 1440×900. [Frozen raw records](assets/desktop-rf-integrated-ci.json) retain the matching build/binary/pack identities and every original comparator.

Network evaluation/optimization differ by 0.61%/0.62% on macOS and 0.62%/0.35% on Ubuntu, passing 5% in this run. The earlier Mac evaluation miss stays recorded. Short simulation differs by 74.02%/62.31% and still fails. Warm launch p95 is 5.085/5.246 s, warm child/data p95 4.255/4.709 s and aggregate idle RSS 859.12/1238.74 MiB; all three original warm/memory comparators fail. Map scheduling proxies are 58.25/55.65 per second and input-to-second-frame p95 34.10/47.10 ms, retaining their nonphysical scope. No budget revision is applied.


## Native-window ordering follow-up — 2026-11-20

The completed macOS job in `44811715322` (execution `66c00a0`, head `dffaf55`)
has two distinct failures. Startup sampling stops at fresh-profile index 2
with a visible, nonloading app window, complete empty document and ready
backend. Separately, RF qualification throws while resizing an undefined
`BrowserWindow` before any RF comparisons. These are not a completed sample
set or budget-only outcome. [Frozen source/artifact observations](assets/desktop-startup-observation-ci.json)
retain both failures and their limited scope.

The RF fixture now waits for Playwright's first actual window and resizes its
matching native BrowserWindow handle. The requested content viewport, RF
inputs, admission, sample count and timing comparators are unchanged. A real
Electron regression deliberately launches with no window and permits its
creation through independent main-process control: the former early-resize
operation fails with the observed TypeError; the corrected operation waits,
sets the required size and retains sandboxed/no-Node renderer isolation. The
regression runs before the existing macOS/Ubuntu native smoke suite. This
harness correction does not explain or waive the blank-renderer failures.


Startup sampling also uses the bounded observer introduced in #208, retaining
asset/API failure identities and exception/console hashes when a launch fails.
It replaces arbitrary exception text in `current_renderer_errors` with the
observer's class/hash/static-frame records. Repeated console messages share a
counted entry. The original sampling clock and readiness waits stay unchanged;
no blank launch is retried or discarded.


### Completed hosted window-ordering qualification

Run `44814425875` completes both platforms on exact execution `a6727b05bbc1009f728e7281079d1286f54f6411`, head `be7fb67`. Each completes all 66 exact RF comparisons, both eight-Cell workflows and 40 startup samples at the asserted content viewport. [Frozen raw hosted/local records](assets/desktop-rf-window-ci.json) retain every sample and original comparator; no blank renderer occurs in this run, which does not explain the earlier intermittent failures.

macOS warm launch p95 is 5.059 s, above 5 s, and warm child/data readiness also misses 4 s; whole-tree idle RSS is 865.08 MiB. Ubuntu passes all four original startup/readiness bounds, while aggregate RSS is 1252.58 MiB. Short simulation median differences are 29.75% / 65.87% (macOS / Ubuntu), failing 5%; network evaluation differs by 0.20% / 0.27% and optimization by 0.29% / 1.00%, passing that comparator. Existing map/input proxy checks pass. These are functional successes and explicit budget failures, not public support or physical responsiveness acceptance.

Clean local `be7fb67` likewise completes all 40 startup samples and both idle measurements: all four startup/readiness comparators pass, while 971.86 MiB full-pack RSS fails 500 MiB. Its command correctly exits nonzero with `BUDGET_REVIEW_REQUIRED` after owned-process/profile cleanup. The hosted Quality run `44814425713` passes both native smoke steps, including controlled real-window creation, plus Ubuntu's full desktop job; its independent macOS development timing remains red.
