# Go 1.27 ARM container follow-up

Scope: local Linux ARM64 final-image checks for [PR #227](https://github.com/Berk-Unsal/atom/pull/227), exact clean source `cfc52306452030c0838c1de82bf10ae89fbdfc07`. This differs from fixed proposal `3efc6b8` and this metadata-only evidence archive. See the [candidate's local Go/snapshot checks](https://github.com/Berk-Unsal/atom/blob/codex/atom-go127-performance/docs/desktop-go127-qualification.md) and [raw container receipts](assets/desktop-go127-arm-containers.json).

| Actual image | Architecture | Process UID | HTTP readiness | Fixed HIGH/CRITICAL findings |
| --- | --- | --- | --- | --- |
| Production backend | Linux ARM64 | 101 | `/readyz`: pass | 0 |
| Core Lab adapter | Linux ARM64 | 101 | `/healthz`: pass | 0 |

Both images build from the clean candidate using its pinned Go 1.27.4 builder and original final Alpine/package pins. Actual image IDs agree between runtime and scanner receipts. The original zlib check observes 1.3.2-r1 in both images. Trivy 0.70.0 uses the unchanged vulnerability scanners, fixed HIGH/CRITICAL scope and nonzero failure policy; no new suppression is added. Owned test containers use `network=none`, publish no ports and are removed, with label-based cleanup verified. Only metadata and scan JSON leave the local fixture, not image layers or dataset/report bytes.

This is functional ARM container and scoped security evidence, not startup/RSS/RF guidance, native package, fresh-machine or release approval. Hosted AMD64 image/SBOM/security and native package/install/dialog checks now pass in the [separate completed CI receipt](desktop-go127-ci-qualification.md); the full original timing/RF run completes while retaining its failed budgets. No user/provider/data/signing/minimum-OS or other gate is self-approved.
