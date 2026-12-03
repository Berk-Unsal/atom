# Go 1.27 completed CI qualification

Scope: [PR #227](https://github.com/Berk-Unsal/atom/pull/227), head `cfc52306452030c0838c1de82bf10ae89fbdfc07`; actual GitHub virtual-merge execution `27103ede85a0fcb594725c94aea3766c1244eaae`. The [raw metadata and all samples](assets/desktop-go127-ci.json) preserve exact source, workflow/artifact IDs and failed guidance. This archive is not the tested code.

Quality completes 11/12 jobs. Both Go vet/race/vulnerability suites, frontend/desktop-host tests and audits, browser tests, data, documentation, immutable inputs and actual AMD64 final-image/SBOM/security jobs pass. Both ARM/Intel Mac package cases, installed Ubuntu X11/native Wayland and both GTK file/Print cases pass. They retain eight-Cell Evaluate/Optimize/Canvas, Version/Project restoration, native OS file/Print, Intel additional system-launch lifecycle and byte-preserving Ubuntu upgrade/removal/purge checks.

| Original guidance | macOS SDK runner | Ubuntu SDK runner |
| --- | --- | --- |
| Warm Go edit ≤5 s | 7.044 s: fail | 3.762 s: pass |
| Same-profile launch p95 ≤5 s | 6.079 s: fail | 3.174 s: pass |
| Same-profile child/data p95 ≤4 s | 5.050 s: fail | 2.818 s: pass |
| Aggregate idle RSS ≤500 MiB | 808.08 MiB: fail | 1,170.31 MiB: fail |
| Short simulation median delta ≤5% | 83.17%: fail | 66.07%: fail |

The full run retains eighty startup observations (twenty fresh-profile plus twenty same-profile per OS) and 132 exact native/standalone RF comparison pairs. All complete RF JSON pairs, metadata and technology comparisons match. Evaluate/Optimize median differences remain within 5% on both platforms. Fresh-profile launch/child guidance and Canvas/input markers pass; markers remain proxies rather than physical presentation/input qualification. Fresh profiles do not establish purged OS-cache cold starts. Full process trees and every raw sample remain in the receipt; PSS is not substituted for RSS.

The same receipt separates the normal full-pack observation from the existing diagnostic sample-pack observation. Summing the recorded process RSS without changing the accounting gives:

| SDK runner | Observed pack | Electron tree, excluding Go (MiB) | Go service (MiB) | Aggregate (MiB) |
| --- | --- | --- | --- | --- |
| macos | full pack | 443.34 | 364.73 | 808.08 |
| macos | sample pack | 388.39 | 13.64 | 402.03 |
| ubuntu | full pack | 791.20 | 379.11 | 1,170.31 |
| ubuntu | sample pack | 784.13 | 15.47 | 799.60 |

These are observations of separate app launches, not a controlled attribution of every byte to dataset contents. The Ubuntu Electron tree already exceeds 500 MiB in the diagnostic sample-pack launch; improving only Go load time or retained heap cannot make that measured aggregate meet the existing limit. The full default pack remains the acceptance input. This breakdown supplies resource-cost evidence for review, without adopting a new budget, switching to PSS, or qualifying declared reference hardware.

Actual AMD64 backend and adapter scan tables each show zero fixed HIGH/CRITICAL OS/Go findings under unchanged Trivy 0.70.0 policy. The [backend SPDX](assets/desktop-go127-ci-sbom-backend.spdx.json) and [adapter SPDX](assets/desktop-go127-ci-sbom-adapter.spdx.json) record Go 1.27.4; the backend also records x/crypto 0.59.0, x/sys 0.50.0 and x/text 0.44.0. [Separate exact-head ARM checks](desktop-go127-container-qualification.md) retain nonroot HTTP readiness and scans. Inventory/technical checks do not grant license or data redistribution approval.

The Mac SDK runner has three virtual CPUs and 7 GiB RAM, below the declared reference. Installed/reference hardware, physical input/presentation, proposed-minimum macOS 14, signing, default-data/provider/license decisions and final-byte release acceptance remain open. Fresh GNOME graphical-manager work is separate and must not be inferred from installed runner cases. Proposal #222 stays at `3efc6b8`; no budget is relaxed, default pack replaced, RF scope changed, issue closed or public native binary/data uploaded.
