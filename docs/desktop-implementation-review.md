# Desktop implementation: integration review

Snapshot: 2026-12-02. This is an unmerged internal implementation proposal for #149–#162, based on main `95389c9` and product 0.13.1. Go, React and production host code retain `c77db9d`/`dd4bbbb` behavior. Follow-ups #224–#226 add actual production-package network qualification, supported tooling/OS security patches and frozen receipts. Consolidated-source qualification remains pending; component passes retain their own source. No issue is declared closed and no release gate is approved here.

The accepted Electron decision and D01 compatibility acceptance are recorded in [#148](https://github.com/Berk-Unsal/atom/issues/148#issuecomment-6666037247). They supersede the original Wails/WebKit recommendation in #147. Existing product contracts, acceptance dependencies and public-distribution gates still apply. The [execution plan](active-issues-goal-plan.md) retains the original work-package order and historical ledger; the smaller PRs remain review units for the combined proposal.

## Issue review map

| Issue | Implementation and verified evidence | Acceptance still open |
| --- | --- | --- |
| #149 | #184: shared React thin host, typed capabilities, menus/About/close, HTTP boundary and no duplicate product implementation. Native/browser checks pass. | Review and integration; no public platform-support claim. |
| #150 | #185/#221: owned dynamic-loopback service, listener/data/UI readiness, bounded shutdown, crash/restart/generation, parent-death and separate direct/system-launch tests pass. | Earlier local focus failures remain unexplained; later passes retain launch order and current-session scope. Review those observations before accepting deterministic supported-environment behavior. |
| #151 | #186/#205/#216/#219: narrow authenticated routing/capabilities, sandbox/CSP/navigation/report isolation, current supported Go/Electron security patches, actual Worker denial and bounded initial-asset loading. | Review the security boundaries and integration. No unrelated open PR is merged or changed. |
| #152 | #187: clean Vite-only dev, 20-edit JSX/CSS HMR, failed-build preservation, safe replacement and cleanup pass. | Latest Mac warm Go 5.311 s exceeds 5 s. Original timing guidance or an explicit justified decision remains required. |
| #153 | #188/#208/#219: native private directories, isolated durable profile, exact workspace/history/artifact persistence, relocation/cache/test-version upgrade and failure recovery pass. | Review; upgrade evidence is the declared test-version fixture, without an invented historical product release. |
| #154 | #189/#203/#210: actual Mac/GTK Open/Save/Cancel, Unicode/file identity, legacy original bytes, conflicts and retained exports pass. | Review the portable-file boundary: independent retained bytes are not promised as fully embedded. |
| #155 | #192: complete pack validation, managed/reference modes, safe registry/recovery, offline map handling and identified/cached OSM fallback are implemented. | Exact default-pack acquisition/notices/redistribution approval, the production provider decision and clean-machine planning remain open. [Current-runtime bounded online probing](assets/desktop-integration-provider-probe.json) passes; it does not approve the provider decision or dataset rights. |
| #156 | #191/#204/#207/#210: shared retained report/review bytes, native Save/PDF and actual configured Mac/GTK Print flows pass. Saved PDF Unicode/text and reference checks are retained. | Review the virtual printed PDF's documented Type 3 extraction limitation. Physical-paper output and PDF/UA are unqualified; those limits are distinct from the verified saved-PDF and configured virtual-printer evidence. |
| #157 | #190/#217/#219: bounded redacted logs, native log discovery, useful failure/recovery paths and fixed-asset rejection observations pass. | Review and integration; no telemetry, crash upload or RF replay is introduced. |
| #158 | #193/#209/#219/#220/#221: all required launch/RF sample counts, exact outputs, native surfaces, faults, eight-Cell/Canvas workflows and timing proxies complete. | Original warm-start/readiness, 500 MiB RSS and short-RF limits still fail. Earlier Mac network misses remain recorded. Reference hardware, installed builds and actual presentation/input acceptance are not supplied by proxies. |
| #159 | #194/#224: actual ARM/Intel production packages, relocation/read-only resources, eight-Cell Evaluate/Optimize/Canvas, retained network Version/Project relaunch, metadata/checksums and native file/Print flows pass at clean `2773966`. | Full #158 acceptance, approved default data and clean proposed-minimum-OS launch remain open. |
| #160 | #201: protected exact-source signing/notarization/stapling/Gatekeeper recipe is implemented and fails closed. | Owned identity/authorization, actual accepted Apple submission and downloaded/quarantined/offline clean-machine ARM/Intel proof are absent. |
| #161 | #195/#218/#224: .deb dependency/sandbox metadata, actual installed X11/native Wayland eight-Cell networks and retained Version/Project restore, native surfaces and version-fixture upgrade/removal/purge preserve user bytes. Corrected package source `2773966` passes both sessions. | Fresh supported GNOME graphical installation and full #158 acceptance remain open. A package-version fixture is not relabeled as a historical product migration. |
| #162 | #202: unified VERSION/build metadata, runtime notices/SBOM, protected candidates, exact-byte promotion and install/update docs are implemented. | Native binary/data upload and public promotion remain gated. Exact candidate approval, clean-machine use, data/provider/license/signing decisions and remaining upstream gates are absent. |

#147 remains the parent tracker. Windows #163 remains explicitly deferred. #87–#90 still require authoritative field/collector/transmitter/measurement and licensed validation evidence; synthetic fixtures and desktop RF parity do not supply that evidence.

## Frozen integrated qualification

[Raw source-bound receipts](assets/desktop-implementation-integration-ci.json) preserve two distinct completed executions:

| Candidate | Execution | Result |
| --- | --- | --- |
| Building strings `0c12124` (#220) | `74d1de1` | All native functional/package/install flows pass. Quality is 11/12, with Mac warm Go 5.182 s over 5 s. Both targets complete 40 startups and 66 exact RF pairs. Original budgets fail; Mac network evaluation also differs by 14.74%. |
| Additional system launch `dd4bbbb` (#221) | `73d34d3` | Direct then system launch pass in ARM CI; system launch passes on Intel. Native/package/install flows pass. Quality is 11/12, with Mac warm Go 5.311 s over 5 s. Both targets again complete 40 startups and 66 exact RF pairs. |

The latter execution has Mac/Ubuntu whole-tree full-pack RSS 742.05/1175.34 MiB, versus 500 MiB. Mac warm launch/child-data p95 5.747/4.748 s exceed 5/4 s; Ubuntu passes all four startup bounds. Short-simulation median differences 74.94%/72.56% fail 5%; evaluation/optimization pass in this later execution. That later pass does not erase the earlier Mac evaluation miss. The eight-Cell/Canvas workflows and timing proxies pass; physical presentation/input is not attested.

Five alternating clean-source loader pairs separately retain the exact complete footprint/tower/demand snapshot while reducing median live Go heap by 21.85%, from 371,374,136 to 290,246,816 bytes. Median load times are 1826.80/1835.54 ms in that comparison; the earlier prototype observed a larger cost. This is a loader allocation result, not a whole-app memory or startup guarantee. No RF scope, precision, dataset bytes or comparator is changed.

Mac file/Print flows use nine actual file-panel actions and two separate Print actions per architecture. Linux uses eleven actual actions in each X11/Wayland session. Original legacy bytes, exact retained Markdown, saved Unicode PDF, ordinary Quit/owned cleanup and immutable bundles retain their assertions. No generated Project/report, app bundle or raw data layer is copied into the evidence.

## Integration and approval boundary

### Terminal main-target execution (recorded 2026-12-02)

[Frozen receipts](assets/desktop-integration-terminal-ci.json) bind head `c77db9d` to execution `2f374c9`. Quality is 11/12: functional checks pass, while Mac warm Go is 6.970 s against 5 s. Both platforms finish forty startups and sixty-six exact RF comparisons each. Full-pack whole-tree RSS is 767.34/1187.23 MiB (Mac/Ubuntu); Mac warm launch/child readiness is 6.560/5.385 s against 5/4 s. Short-simulation median differences are 51.34%/73.05%; network evaluation/optimization pass this execution. Earlier misses remain retained.

Actual Sector package/native-file/Print flows pass on both architectures, and both Linux dialog/install sessions pass. The additional Intel SDK system-launch lifecycle fails at second launch: its owned second instance is not observed to launch and exit within ten seconds. ARM direct/system launch passes. This newer failure supersedes any inference of universally passing current Intel lifecycle coverage from #221's earlier source; it needs investigation with the original bounds and ownership checks retained. These receipts predate the additive production-package eight-Cell fixture and cannot qualify it.

Review the independent Go security change #205 and the smaller implementation PRs alongside the combined diff. The combined source contains the supported runtime patches, legacy fixes and startup fix; older standalone green receipts do not replace current integrated qualification. Preserve existing browser, Docker and headless behavior, canonical VERSION and unchanged RF/project/report contracts.

Merging internal implementation, accepting individual issue criteria and authorizing public desktop distribution are separate decisions. `desktop/data-redistribution.json`, `desktop/signing-authorization.json` and `desktop/release-gates.json` remain pending. The [budget proposal](desktop-performance-budget-review.md) remains a proposal requiring the declared hardware/installed-build evidence and an explicit resource-cost decision. GitHub's [retired macOS 14 runners](https://github.blog/changelog/2026-10-01-github-actions-macos-14-runner-image-retirement/) and the absence of registered repository runners leave minimum-OS testing dependent on a separately available machine. No paid infrastructure or identity is provisioned.

Do not close issues solely because their implementation PR exists, mark failed budgets passed, populate approval records from test results, publish default data without its exact-hash review, or create a release/tag as part of this integration review.

## Current native provider probe

Clean local source/resources `900382a` pass the [single-visible-tile probe](assets/desktop-integration-provider-probe.json) on the integrated runtime. The fixture adds only an extra deny rule for other OSM grid images. The fixed tile returns HTTP 200 at 256×256, requests use `A.T.O.M/0.13.1` with the project contact URL and no authorization header, and normal native HTTP cache is reused after process relaunch. No map panning/zooming, area prefetch, private key or raw tile upload occurs. Routine CI continues blocking public OSM from process startup. This is one local provider observation, not a service guarantee, installed/minimum-OS proof or data/provider approval. Official OSMF/Stadia documentation was rechecked on 2026-11-30 in the [separate data/provider review](desktop-data-redistribution-review.md).
