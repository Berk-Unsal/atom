# Production macOS file-panel qualification

Status: the complete nine-operation native file flow passes on hosted arm64 and Intel macOS 15 for #154/#156/#158/#159. Earlier partial failures below retain their original scope. Physical/minimum-OS/signing/performance/rights acceptance remains separate. Unit selectors and local refusal are supporting evidence, not native file-panel acceptance.

The macOS package matrix launches the actual production app, copied outside the repository under a Unicode/space path and made read-only. HOME and document paths belong to one private owned temporary tree. System Events targets the exact PID and `io.github.berk-unsal.atom` bundle ID. No Electron dialog method, selected path response, filesystem operation, shared serializer or RF request is replaced.

The driver identifies native sheets/dialogs with unique bounded Cancel and Open/Save controls. Before confirming, it uses the real Go to Folder sheet to reach the owned destination and sets the actual Unicode filename where needed. It requires exact field readback and an enabled confirmation control. The observed buttonless macOS path sheet instead requires its unique focused field and one native Return key confirmation. Ambiguous panels, controls outside their panel, unknown operations, escaped/symlink targets and foreign/nonprivate roots fail closed. An uncertain input failure is never retried. Bounded diagnostics record only native marker roles/frames and label classifications, excluding file-list contents and report/document accessibility text.

The intended complete flow mirrors the proven Linux file checks:

1. Export current inputs, open an actual schema-2 Project with an unexpanded legacy Scenario, rename through the shared UI and Save As to a Unicode portable path.
2. Cancel Save As and Open, preserving exact bytes, workspace and association. Open the saved file and verify its actual filesystem identity.
3. Run Sector once explicitly, Save Version and prepare the shared report. Save Markdown with its exact retained hash and Save PDF with selectable Unicode Project/Run text.
4. Cancel a later PDF destination, preserving existing PDF and retained artifact hashes. Save the associated Project, require every association clean and prove unrelated Version/report saves leave the original legacy Project bytes exactly unchanged.
5. Ordinary Quit reaps owned app/Go processes; bundle inventory remains unchanged and the RF trace contains exactly the one explicit Sector request.

There are nine real file-panel operations. Generated portable files, Markdown, PDFs, app bundles and default-data bytes are excluded from uploads. The workflow retains the JSON receipt and failure screenshot only. Print has its separate [complete configured proof](desktop-macos-print-qualification.md); this follow-up does not substitute file Save for native Print or claim physical output, signed/quarantined downloads or clean minimum-OS installation.

Ten host regressions cover selector identity/bounds/ambiguity, cancellation with disabled confirmation, owned Unicode paths/traversal, refusal before desktop access/dependency resolution uncertain AXPress delivery and Foundation’s truthy nil attribute wrapper for a new Save target. JavaScript/JXA compilation and a read-only Foundation ownership/path-alias probe provide supporting local validation. Personal file dialogs and settings were not operated. Actual hosted native execution and resulting source-bound evidence remain required.


## First hosted attempt

Arm64 run `44816733172`, execution `4a91d19f9380a2deb8ad4a9b12170b6765f120d6` from head `9a5ae95`, passes production package smoke and the separate actual Print flow, then stops during its first Export destination. The actual native Save sheet has the expected labeled filename, Cancel and Save controls. Cmd+Shift+G opens a second native path sheet with one enabled text field and no Go/Cancel buttons, so the initial selector stops at the missing controls. No file operation is completed, and owned cleanup reports no error. [Frozen first-attempt evidence](assets/desktop-macos-files-first-ci.json) retains that failed scope.

The selector now supports this observed buttonless layout only for an unambiguous native path sheet with one bounded text field. Before one Return key event, it requires exact owned destination readback, actual field focus and the expected process remaining frontmost. Two new cases reject unfocused, ambiguous or out-of-panel fields. Input delivery failures still propagate without retry; actual corrected execution is pending.


## Real Export and subsequent Open timeout

Arm64 run `44818037738`, execution `4ae513fa56d05618c88d7baa30953b8cfe60cf39` from head `02691bb`, completes the actual Export panel, focused Go to Folder Return and Save. The harness reads the resulting file and verifies its shared draft before preparing the schema-2 legacy file. The next Open driver is terminated by the original 100-second bound without a completed receipt. [Frozen partial evidence](assets/desktop-macos-files-export-ci.json) records the one completed operation and error cleanup; ordinary Quit and the full nine-operation flow have not passed.

The driver now excludes native file browsers, rows, sidebars and scrolling inventories from inspection. It needs only dialog controls because the native path sheet selects the exact owned destination. A regression catches the prior file-list traversal before this change and passes after it. Bounded phase markers identify target validation, process selection and each native control wait if another call stalls. No wait is increased, input repeated or assertion removed. Actual corrected hosted execution remains pending.


## Save As association observation

Arm64 run `44819718002`, execution `80cb5ebf967fe63a9180200f49901fff1ae8e893` from head `c5bd9d4`, completes three actual panel operations: Export, legacy Open and Unicode Save As. The imported legacy Scenario reaches the shared UI rename, but the fixture then times out at its combined literal-path/clean-state predicate. [Frozen partial evidence](assets/desktop-macos-files-save-ci.json) does not establish which predicate failed or claim a clean association.

The check now records clean status, literal spelling, Unicode-equivalent filename and filesystem identities separately. Acceptance still requires an explicit clean flag plus the exact chosen file **and parent directory** by device/inode, with an equivalent Unicode filename. This handles macOS directory aliases and canonical Unicode spellings without accepting another same-content file or another chosen directory. Four real-filesystem regressions reject dirty/missing associations, byte-identical different files and same-inode links under a different parent, while accepting a canonically equivalent filename for the same file. All project-content, hash, cancellation, legacy and final-Quit assertions stay intact. Corrected actual execution remains pending.


## Complete arm64 and Intel verification — recorded 2026-11-30

[Run 44821332592](https://github.com/Berk-Unsal/atom/actions/runs/44821332592) passes both architectures on exact execution `7e350d124021808e56214324b25c0bdb653b5e85`, head `0d57642`, with Electron 44.10.2. Each actual read-only relocated production app completes all nine file-panel operations, exact retained Markdown hashing, Unicode Save PDF and its cancellation, same-file Open, original legacy Scenario/Project preservation, final clean associated Projects, ordinary Quit and owned-child cleanup. Bundle inventory is unchanged and cleanup reports no errors. Each file flow records one explicit Sector request only.

[Scoped raw evidence](assets/desktop-macos-files-ci.json) binds source, architecture, native panel/control frames, output hashes and artifacts `14672198387` (arm64) / `14672915711` (Intel). Absolute owned document paths are redacted; actual decomposed filename spelling and all identity/clean flags are preserved. Both receipts show a clean association, the same file and parent identities and equivalent Unicode filename despite a different literal path spelling. No Project content or scientific values were normalized to pass the check.

The same package jobs also pass their separate actual Print flows, with two native controls and one explicit Sector request in each separate owned app/profile. These are independent sessions; they are not relabeled as one eleven-action macOS session. Generated project, report, PDF, app and default-data bytes were not uploaded. The complete source retains the earlier failed attempts for review.

Local supporting validation is 184 host tests, including ten native-selector/guard/bridge cases and four real-filesystem identity regressions; 20 docs tests, docs/claim/version/action checks, JavaScript/JXA compilation and actionlint pass. The independent Quality run retains a macOS development timing failure, and original production performance budgets remain failures. Signed/quarantined downloads, clean proposed-minimum-OS machines, physical printing and rights/provider/license decisions remain separate acceptance gates. This proof predates the later supported Electron runtime refresh and is not evidence for that new runtime until requalified.
