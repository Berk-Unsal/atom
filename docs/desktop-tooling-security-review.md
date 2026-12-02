# Desktop/frontend tool dependency security follow-up

Snapshot: 2026-12-02, product 0.13.1, unmerged follow-up to #151/#162 and integration #222. These dependencies serve linting, development and package assembly. This review does not claim a demonstrated attack against the shipped planning app, approve desktop distribution or change the deferred Windows scope.

The current registry audit of the integration's locked dependency graphs reports four frontend findings (one critical, three moderate) and four desktop findings (one critical, one high, two moderate). The [raw before/after audit record](assets/desktop-tooling-security-audit.json) preserves advisory details, exact lock hashes and scopes. This newer observation does not rewrite earlier dated zero-vulnerability receipts.

| Dependency | Previous lock | Updated lock | Scope |
| --- | --- | --- | --- |
| ESLint | 10.14.0 | 10.16.0 | Existing frontend major/range; upstream now requests the fixed matcher line. |
| @eslint/config-array | 0.23.5 | 0.23.7 | Upstream ESLint dependency. |
| minimatch | Frontend 10.2.6; desktop 11.0.5 | 11.0.10 | Upstream frontend resolution; existing scoped desktop ASAR override. |
| cross-spawn | 7.0.6 | 7.1.2 | Both tool graphs; stays on major 7. |
| glob | 14.0.4 | 14.0.6 | Existing scoped desktop ASAR override; patched major 14. |

The matcher update also changes its brace-expansion dependency from 5.0.12 to 5.1.2 and adds its upstream nonrecursive matcher helper. Frontend declared version ranges remain unchanged. Electron 44.11.6, packager 20.3.0, Go, React/Vite, application/RF/data code and canonical VERSION remain unchanged. The separate cross-spawn 8 and glob 15 major releases are not adopted.

The reviewed upstream advisories cover [cross-spawn Windows batch argument injection](https://github.com/advisories/GHSA-ghv9-86vm-4v8m), [minimatch globparts amplification](https://github.com/advisories/GHSA-g3hv-75wg-m249), [literal escape matching](https://github.com/advisories/GHSA-c859-jr93-m5j4), [additional minimatch findings](https://github.com/advisories/GHSA-cf2h-pxjq-68xw), [minimatch follow-up](https://github.com/advisories/GHSA-hqmv-qgp3-jx75) and [glob ignore-pattern expansion](https://github.com/advisories/GHSA-qxr8-q827-836c). The stored audit contains their affected ranges; the selected versions are outside those ranges. Actual exploitability depends on platform and attacker-controlled inputs, rather than the aggregate audit severity alone.

Targeted lock updates and clean `npm ci` installations produce zero audit findings in both graphs. Frontend lint, all 813 frontend tests, production frontend build and all 194 host tests pass. Clean ARM64 source/resources `391a946` build and assemble successfully with the patched tools; its actual relocated/read-only production-package Sector/Version/report/PDF/Save/relaunch/Quit smoke passes, retaining exact restored content, unchanged bundle and owned-child cleanup. The raw record includes this source-bound receipt. This branch starts at integration `c77db9d`; #224's additional eight-Cell package fixture remains a separate follow-up and is not claimed by this Sector receipt. Hosted checks remain pending. Dependency upgrades use the existing suites and audits; no implementation-mirroring tests or application privilege changes are added.
