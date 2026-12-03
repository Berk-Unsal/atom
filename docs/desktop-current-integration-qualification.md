# Current desktop integration qualification

Scope: [draft PR #222](https://github.com/Berk-Unsal/atom/pull/222), head `c0827c41726b3c8cb92172b2c18daf3c41d94aef`; actual GitHub virtual-merge execution `ad36b203278b35e53fe0383320afebb25e9df641`, with main parent `95389c9b83d3658167fe2d711759ddc6d6cb25d8`. Both commits have tracked source tree `b3e1d7bd60784429af542540a93ce1666cb0ffa0`. Tree equality does not make their build metadata or binaries identical. The [complete receipt](assets/desktop-current-integration-ci.json) retains terminal workflow jobs, artifact IDs/ZIP hashes, original JSON hashes, every startup observation and RF pair. This archive is not the tested source or release approval.

| Completed workflow | Result |
| --- | --- |
| [Quality 47195490673](https://github.com/Berk-Unsal/atom/actions/runs/47195490673) | 11/12 jobs pass. Mac functional development loop passes, but warm Go timing fails. |
| [Production qualification 47195490430](https://github.com/Berk-Unsal/atom/actions/runs/47195490430) | Both targets finish all samples and exact RF comparisons; original performance guidance fails. |
| [ARM/Intel packages 47195490436](https://github.com/Berk-Unsal/atom/actions/runs/47195490436) | Both pass, including native files and configured Print. |
| [Ubuntu packages 47195490599](https://github.com/Berk-Unsal/atom/actions/runs/47195490599) | Installed X11/native Wayland and byte-preserving version-fixture upgrade/removal/purge pass. |
| [Native dialogs 47195490438](https://github.com/Berk-Unsal/atom/actions/runs/47195490438) | Actual GTK file/PDF/Print flows pass in both sessions. |

## Original performance guidance

| Criterion | macOS SDK runner | Ubuntu SDK runner |
| --- | --- | --- |
| Warm Go edit ≤5 s | 9.574 s: fail | 4.185 s: pass |
| Same-profile launch p95 ≤5 s | 5.442 s: fail | 3.195 s: pass |
| Same-profile child/data p95 ≤4 s | 4.489 s: fail | 2.840 s: pass |
| Aggregate full-pack idle RSS ≤500 MiB | 781.81 MiB: fail | 1,182.82 MiB: fail |
| Short simulation median delta ≤5% | 37.44%: fail | 72.02%: fail |
| Evaluate median delta ≤5% | 3.77%: pass | 0.36%: pass |
| Optimize median delta ≤5% | 2.42%: pass | 1.10%: pass |

Each target retains twenty fresh-profile and twenty same-profile startup observations, plus sixty-six exact native/standalone RF JSON comparisons: eighty startups and 132 exact pairs overall. All complete RF responses and hashes match. Fresh-profile launch/child p95 is 5.920/4.782 s on Mac and 3.192/2.838 s on Ubuntu, within the original 10/8 s guidance. Fresh profiles do not establish purged OS-cache cold starts. Canvas/input markers pass as proxies; they do not qualify physical presentation/input. Full process-tree RSS remains the accounting basis, with the full original dataset. No revised budget is adopted and no cross-run improvement is inferred from different runner measurements.

The Mac runner is an Apple M1 virtual machine with three logical CPUs and 7 GiB RAM, below the declared four-CPU/16-GB reference. Ubuntu records four Xeon 6975P-C CPUs and 16,464,269,312 bytes RAM. Neither SDK measurement supplies missing installed/reference-hardware acceptance. Both development loops retain passing functional HMR/rebuild/failure/recovery/cleanup sequences; the Mac job fails its strict original timing assertion.

## Functional and security evidence

Actual ARM/Intel relocated read-only package flows preserve eight-Cell Evaluate/Optimize/Canvas, retained Version/Project restoration, unchanged bundle bytes and owned exit. Both architectures pass native Open/Save/cancellation, legacy original bytes, exact retained Markdown, Unicode saved PDF and actual configured Print cancellation/submission. The additional Intel SDK system-launch lifecycle passes. Installed Ubuntu cases retain root-owned launch and user bytes across the explicit package-version fixture; that fixture is not a historical product migration. Both separate GTK dialog cases preserve original files, associations, reports and queue state through cancellation, completed local output and ordinary Quit.

Both Go vet/race/vulnerability suites, frontend/desktop-host checks and audits, browser tests, dataset validation, documentation/drift/version/policy/pins and actual AMD64 container security pass. Four backend/adapter OS/Go scan rows report zero fixed HIGH/CRITICAL findings under unchanged Trivy 0.70.0 `ignore-unfixed`/exit-1 policy, without new suppression. Actual hosted [backend SPDX](assets/desktop-current-ci-sbom-backend.spdx.json) and [adapter SPDX](assets/desktop-current-ci-sbom-adapter.spdx.json) retain Go 1.27.4. Inventories do not establish license approval; earlier separately sourced ARM scans remain historical evidence.

The [complete fresh GNOME pair](desktop-fresh-gnome-complete-qualification.md) executes head `c0827c4` directly, separately from this merge execution. Both X11 and native Wayland pass actual Software installation, normal uninspected ext4-profile desktop launch, real native files/Unicode PDF/Print and full-layer managed/reference dataset integrity/identity/persistence. Supporting network workflows supply chooser responses; separate native cases operate real OS controls without supplied results. The fresh machines establish scoped functional behavior, not full D11/reference/performance acceptance.

The portable receipt archive excludes generated Project files, report HTML/PDF/ZIP, app binaries and raw data layers. Existing native CI artifacts separately retain raster print previews used for OCR. This is not a claim that all workflow artifacts exclude report imagery.

## Remaining acceptance

Main remains unchanged; #227 is integrated into the #222 proposal branch, not main. Original performance/reference evidence, proposed-minimum macOS 14, exact default-data redistribution/provider/license decisions, signing/notarization/quarantined offline acceptance and final-byte release gates remain open. No public native binary/data upload, release, issue closure or approval-record population follows from these technical passes. The [issue acceptance map](desktop-implementation-review.md) and [active plan](active-issues-goal-plan.md) distinguish reviewable implementation from accepted issues.
