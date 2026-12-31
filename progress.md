# Progress

## Financial report filter UX

- Grouped existing controls into independently expandable sections, added visible labels, localized display titles and added Persian translations. Report identifiers and filter names are unchanged.
- On the isolated worker Desk, all three reports opened at desktop and mobile widths in English and Persian; section toggles preserved filter values. The marked worker migration and all 57 Item Coding integration tests passed. XLSX generation and synthetic financial reconciliation passed. The existing main Cloud site was upgraded at 5906f67 and its English Desk was checked on QA-T01; Persian main-site and print acceptance remain unverified. See session-handoff.md.

## Trial Balance Sprint 4 acceptance — partial

- On the marked isolated worker, compared four posting accounts to native ERPNext Trial Balance to two decimal places at fiscal-year start and mid-year; all six values and the balance equation matched. Tested three formats, cancelled journal exclusion and readable XLSX. A filtered single-account case now warns that the subset can be unbalanced and is not the whole company.
- Opening-entry flags, multiple Finance Books, period-closing entries, live Desk and merged Excel headers remain unverified. This is not final production acceptance. See session-handoff.md.

## Trial Balance grouped headers — Sprint 3

- Added report-specific two-row monetary headers with Persian labels. DataTable column reordering is disabled for this report to keep each pair together.
- A standalone browser fixture using installed frappe-datatable 1.22.0 passed three formats, repeated switches, English and Persian, sorting and resize interactions. The running ERPNext site was unavailable; live Desk, scroll, accessibility and Excel regression remain unverified. Standard Excel export retains individual column labels without merged groups.

## Trial Balance format selector — Sprint 2

- Added two-, four- and six-column display formats on the existing report; six is the default. The report retains its calculation paths and returns the same row values.
- Focused unit tests and the marked worker scenario passed for all three column sets and unchanged closing values. Real Desk refresh and grouped headers remain unverified; grouped headers belong to Sprint 3. See session-handoff.md.

## CFO native alignment work in progress

- Added preliminary voucher category and subtype selection, mapping validation, permission-checked source subtype resolution, and a distinct analytical difference label. The work is not release ready.
- Fourteen finance unit tests passed; the isolated worker synthetic balance case reported assets 200, equity 160, profit 40 and difference 0. Fast Harness checks passed. Desk selection, all source types and custom hooks, and year-end reconciliation remain unverified. See session-handoff.md.

## Eiva CFO first-install demo release

- Prepared the installation guide for a guided first-install demonstration of the three CFO reports in the existing `hamers_item_coding` app. The reports remain disabled by default; an administrator must review mappings before enabling them.
- Kept D05/D06 open: cross-DocType global voucher numbering is not implemented, and company-specific financial acceptance was deferred for this demo build. The release guide and Persian operator guide state this limit.
- Fast Harness verification passed (100/100); all 13 Harness host tests passed. No IRR dataset was used or required for this pass.

## Persian finance report UI and Excel

- Verified the three layouts in Persian Desk and tested the standard Excel dialog. Verified exported XLSX numeric cells and Persian headers. The prior Item Coding suite passed all 57 tests after the upgrade. See [handoff](session-handoff.md).

## Three CFO reports on Cloud

- Installed Account Ledgers and Semantic Balance Sheet alongside Semantic Trial Balance. Added shared analytical filters, approved ledger-number and category maps, and paged analytical posting evidence.
- Checked all three report routes and the default off switch in authenticated Desk. Accounting and coding row fingerprints matched before and after migration. Verified native and analytical totals and CSV on the isolated worker. See [handoff](session-handoff.md).

## Eiva Trial Balance on the main Cloud site

- Backed up and migrated the existing `hamers.localhost` to `888fa99`. Company, Account, GL Entry, Item, Item Group and allocation row fingerprints matched before and after.
- Verified the app title, authenticated Desk, five report levels and the disabled HTTP 403. Existing QA-T01 turnover reconciled in a read-only smoke. See [handoff](session-handoff.md) for deployment evidence and pending finance acceptance.

## Eiva title and Trial Balance

- Set the app title to Eiva Persian Frappe. Kept the installed app ID and Item Coding module.
- Added the native Desk Script Report, per-site switch and explicit level map. Migrated the existing isolated Import worker site and verified the report and CSV with a temporary Accounts Manager role and a synthetic journal. See [handoff](session-handoff.md) for proof and remaining checks.

## CFO Reporting foundation, 2026-12-24

- Added the Eiva CFO Reporting module to the existing `hamers_item_coding` app. Implemented the account-level balance projection and verified five focused cases with Bench Python. The fast Harness and its 13 host tests passed.
- Started the existing database and Redis containers and ran a read-only inventory. The active site contains two USD companies and 14 synthetic GL rows in `QA-T01`. Native Trial Balance returned six posting-account rows. All amounts stayed in the reconciliation output when no approved level mappings were supplied. See the [session handoff](session-handoff.md).

## Explicitly mapped Attribute concurrency, 2026-12-13

- Tested Attribute-first contention against Item and native Variant insertion, plus Variant-first contention against a mapped Attribute edit. Lock timeouts and mapped-value validation safely rolled back; retries either created one valid Item/Variant or safely rejected the still-contradictory rename. Native values, specifications, signatures, codes, allocations, and counters remained consistent. See the [session handoff](session-handoff.md).

## Native Attribute concurrency follow-up, 2026-12-13

- On marked disposable `hamers.localhost`, Attribute-first races against ordinary Item insertion and native Variant insertion both timed out with MariaDB 1205, then each retry succeeded once after the Attribute transaction committed. Reloaded signatures matched recomputation; Item Codes, allocations, and counters remained consistent. The existing Item-first timeout remains the only opposite-order control. See the [session handoff](session-handoff.md) for per-case snapshots and limits.

## HPI Catalog Baseline import Desk verification, 2026-12-12

- On marked disposable `hamers.localhost`, the authorized Desk user applied a leading-zero prefix baseline and safe floor increase, while stale preview, protected floor reduction, reassignment after issuance, and retired-prefix reactivation were rejected without unintended state changes. A corrected floor row was retried successfully; the unauthorized user was denied in Desk and by the app action. See the [session handoff](session-handoff.md) for exact messages, versions, counters, audit evidence, and commands.

## Direct specification synchronization fix, 2026-12-10

- Desk Preview now sends the current coding type; Apply reuses the same arguments. The focused regression, all 57 app tests, fast harness, and authorized/restricted Desk checks passed. See the [session handoff](session-handoff.md) for results and the unrelated page-island/integration-version blockers.

## Specification workflow Desk verification, 2026-12-10

- Specification Import, explicit conflict resolution, stale and restricted rejection, and both Item moves passed. Synchronize Item Specifications Preview failed with a missing coding type argument. See the [session handoff](session-handoff.md).

## Persian Desk warning verification, 2026-12-10

- Both Persian Desk role cases passed. The matching Item link opened for the reader, and the owner-only user could save a control Item and saw only the generic warning on the duplicate. Both rejected saves left Item, allocation, and counter state intact. See the [session handoff](session-handoff.md).

## Data Import worker verification, 2026-12-10

- The isolated Frappe worker processed the original Item import and the same-record retry. The conflicting row used no serial, and the corrected row issued one code. See the [session handoff](session-handoff.md).

## Persian duplicate warning fix, 2026-12-09

Added the exact full-message key used by `duplicate_item_message` to the Persian
translation catalog. Frappe's translator now returns the Persian detailed warning
for authorized readers; the separate generic key remains translated for users
without Item read access. Focused translation and duplicate-rejection app tests
passed on the disposable Frappe 16.65.0 / ERPNext 16.62.0 site. The real Desk
role-based display remains untested. See the latest [session handoff](session-handoff.md).

## Release candidate 1.2.0 and mapped Variant fix, 2026-12-09

The supplied catalog export matches the approved baseline for 37 families,
139 leaves and all historical floors. Native Item Variant creation now
derives explicitly mapped Hamers specification values from the selected
native attributes, including the multiple-Variant queue path; normal Item
saves and Data Import still reject contradictory values. Frappe v16.65.0 /
ERPNext v16.62.0 migration, asset build and all 56 app tests passed. Fast
harness checks scored 100/100 and all 13 host tests passed. Real Desk testing,
worker retry/log behavior and live Item/allocation/Series reconciliation remain
unverified. See [release guide](docs/release.md) and [handoff](session-handoff.md).

## Stage 3 review, 2026-12-09

Item move specifications now use explicitly configured meaning keys, preserve
source values for review and record confirmed destination values in the move
audit. Stage 3 Desk acceptance remains unverified due to the documented browser
errors; see the session handoff for runtime evidence and remaining Stage 1/2 gates.

## Current state, 2026-12-07

Hamers Item Coding 1.1.0 is integrated into `main` through PR #1 at `de31acb`.
The imported app source is `832ba87787bd21b6d24348418eb5f529a919249f`.

Sprint 3 adds the **Move to Item Group** preview and confirmation. It preserves the same Item and its historical code evidence, validates destination specifications, and records the new code and move audit in one transaction.

Sprint 4 validates family and leaf title corrections and Item moves end to end. Its current release pair remains Frappe v16.63.1 and ERPNext v16.62.0. See [Sprint 4 acceptance](docs/hamers-sprint4-acceptance.md) for exact versions, test commands, results, operator steps, and unsupported cases.

The tracked v16.61.0 Harness integration gate remains available for the original pair.

## Sprint 3 verification, 2026-12-07

- Rechecked Frappe v16.63.1 and ERPNext v16.62.0 against the official tags and compatibility metadata.
- Fast verification scored 100/100. All 13 host tests, smoke, migration, and the Hamers asset build passed.
- All 39 Bench tests passed, including the earlier sprint gates and rollback after allocation, rename, and issuance. The Desk check moved a leading-zero Item code. Concurrent tests verified unique issuance, a repeated confirmation, and both orderings of a competing dependency write.
- See the [handoff](session-handoff.md) for commands, release commits, and scope limits.

## Sprint 4 verification, 2026-12-07

- The official stable-v16 release listings still select Frappe v16.63.1 and ERPNext v16.62.0; no earlier acceptance suite needed a version-change revalidation.
- On the matching marked MariaDB site, the read-only smoke check, migration, and all 40 app tests passed. The new regression test blocks purchase, sales, BOM, Work Order, and stock-ledger references before destination allocation.
- A System Manager/Item Manager corrected one family and leaf in Desk, then moved the same Item with a Comment link. Its code changed from `9980010001` to `9980020001`; the old allocation and move audit remain traceable. Desk confirmation took 2,916 ms in this single-item, one-Comment observation.
- Normal issuance concurrent with two duplicate confirmations produced two distinct codes; a late Comment and an existing Item Price blocked unsafe moves. See the [acceptance record](docs/hamers-sprint4-acceptance.md) for detailed scope and test limits.

## Sprint 2 verification, 2026-12-07

- Initialization and the fast verifier scored 100/100. All 13 host tests passed.
- The tagged Frappe v16.63.1 and ERPNext v16.62.0 pair remains the newest compatible stable v16 pair.
- The smoke check, migration, and all 35 Bench tests passed on the marked disposable site. The new tests cover family and leaf correction, native display names and Links, allocator continuity, permissions, collisions, structural guards, rollback, and historical replay.
- The Bench asset build passed. A Desk operator corrected a family and leaf and verified the audit, unchanged Item Code, and tree.

## Sprint 1 verification, 2026-12-07

- Initialization, the fast verifier, and all 13 host tests passed.
- Read-only smoke, migration, and all 31 app tests passed on a new matching disposable MariaDB site. Three tests cover save and Data Import guards, native rename and merge guards, and allocation past a reservation.
- Frappe's Semgrep rules reported zero findings on the changed test file. See the [handoff](session-handoff.md) for commands, tags, commits, and coverage limits.

Sprint 1's app suite and title-correction design are documented in the [baseline](docs/hamers-sprint1-baseline.md).

## Handoff verification, 2026-12-07

Initialization and the fast verifier passed. All 13 host tests passed.
This documentation update did not rerun Bench or Desk checks.

## Integration evidence, 2026-12-05

- Fast checks passed with a structural score of 100/100. All 13 host tests passed.
- Read-only integration passed on the linked checkout. Migration and 28 app tests passed on a marked disposable MariaDB site.
- Both GitHub Actions runs for PR #1 passed their host checks.

See [Hamers development](docs/hamers-development.md) for runtime commands, versions, and coverage limits.

## Harness history

- The original foundation was verified on Frappe 16.56.0. The independent scaffold and reuse checks are recorded in [validation evidence](docs/validation.md).
- Studio support verified eight pinned skills, including an independent source and SHA256 check for the Studio skill at Frappe 16.60.2. Fast checks scored 100/100 and eight host tests passed. Studio runtime was outside that test run.
- On 2026-12-02, `feat-007` verified local Conventional Commits and independent state for generated projects. Initialization passed on repeat, fast checks scored 100/100, all 10 host tests passed, and `git diff --check` passed.

## Native financial report filters

The three financial reports use Frappe's collapsible filters and separate checkbox area. Added a reset action, hidden-filter count, and report-scoped RTL and resize handling. Fast checks, 15 finance unit tests, 13 harness tests, synthetic combined filters, Persian Desk at desktop and mobile widths, and spreadsheet exports passed. Print HTML and Chromium PDF rendered. Frappe PDF returned HTTP 500 because wkhtmltopdf is absent; physical printing and production data were not tested.

## Account-level proposals

Added a settings dialog for company-scoped, reviewable account-level proposals. Only four explicit HamersPlasma rules are proposed after matching account title and parent number; other accounts remain unclassified. The dialog adds only selected rows to the unsaved settings form and preserves existing mappings. Two focused unit tests and a read-only Desk exercise passed; 179 accounts returned four suggestions. Save and reload on the isolated site passed, including excluding the saved mapping on the next proposal. Persian browser rendering remains unverified.

## Account-level proposal repeat and display checks

On the isolated worker, adding a new mapping while one already existed, reopening before and after save, editing and deleting a mapping, and rejecting a duplicate all passed. A simulated out-of-order company response confirmed stale suggestions are discarded and the add action is disabled while loading. The Frappe MultiSelectList undefined description issue was corrected; English and Persian default labels were observed. Fast verification and 17 focused financial tests passed. The worker's test settings and user language were restored.

## S02 isolated native profit parser

A non-whitelisted prototype parses ERPNext 16.62.0 Balance Sheet output on the marked S00 worker only. It rejects unknown structures, unsupported filters, cross-year comparisons, and unreconciled totals. Native accumulated multi-year profit combines years, so it cannot be called individual-year profit. Real English and Persian worker tests covered closed zero, current profit 75, unclosed profit 75, and loss -200. Tests used rollback. Seven parser tests, 17 finance tests, and fast checks passed. The prototype is not production-ready. Individual retained-earnings account identification, cross-year profit, more period and permission cases, native PDF, and template account coverage remain open. See session-handoff.md.

## S03 independent fiscal-year comparison

A worker-only comparator runs the S02 parser once for each complete consecutive fiscal year. It validates fiscal-year records, company assignment, overlaps, permissions, and supported filters. On the S00 fixture, separate 2026 and 2027 reports returned profit 75 and loss -200 in English and Persian. Tests also covered closed zero, unclosed prior profit, two finance books and a book-specific entry, repeat runs, and rollback. A third year is blocked because the native 2025 report omits a root total required by S02. Individual retained earnings remains unidentified. This is not a public report or production feature. See session-handoff.md.

## S03: omitted liability total

The isolated native adapter now verifies a missing Liability section through same-scope native calculations and unrounded values before supplying a zero total to the S02 parser. A three-year S00 comparison, zero-net liability activity and nonzero liability were tested in English and Persian on the marked worker. The no-account case is simulated. Retained earnings remains unidentified. See `docs/s03-native-liability-validation.md` for the native rule, evidence and limits.

## S04 account coverage prototype

The marked-worker validator records missing, overlapping and ambiguous posting-account selection using native Account Data filters. It separates calculated rows, native Balance Sheet signed amounts and semantic mapping diagnostics. Synthetic tests covered 37 accounts, omission 7 IRR, overlap 25,000 IRR, contra -10 IRR, zero-net turnover and company isolation. S02/S03 and finance regressions passed. The validator does not certify calculated formulas or public reports. See `docs/s04-account-coverage.md`.

## S05 formula-path prototype

A worker-only diagnostic traces native Account Data references through supported additive formulas to caller-selected totals. It keeps S04 selection status separate, checks native source values and independently calculated totals, and fails closed on unsupported paths and special profit sources. Tests covered repeated, cancelled and nested references, signs, closing years and permission denial. Target approval, special profit proof and public integration remain open. See `docs/s05-formula-inclusion.md`.

Native `FinancialReportEngine` processing of the closed 2027 PoC returned GTA and GTL of 51,275 IRR but a PROFIT row of 75 IRR. The independent native Balance Sheet reported current and unclosed profit as zero. Matching grand totals did not validate the profit path. The prototype now also checks native dependency order and refuses disabled or hidden final targets.

## S06 isolated native two-sided bridge

A worker-only native template bridge injects independently validated current and unclosed profit into explicit zero placeholders, checks S04/S05 separately, traces both profit paths, reconciles each row to native and returns native segmented output. Synthetic three-year, closing, -200/75, contra, omission, overlap and duplicate cases were tested. PASS applies only to isolated numeric and segment structure; public reporting, approved targets, retained earnings, currency metadata, screen RTL and print/export remain unverified. See `docs/s06-two-sided-prototype.md`.

The S06 bridge also refuses to render a numeric table when its native presentation collector differs from the earlier validated account balances. It only runs on the marked `hamers.localhost` worker with database port 13317. See the S06 evidence document for the financial checks and limitations.

## S07 partial: segment currency metadata

The isolated S06 output now points each native segmented Currency column to its own segment currency field. The metadata adapter copies columns, rejects missing segment fields and leaves amounts unchanged. The preview route, browser checks, EUR display, comparative interface, permissions, Excel, native print and PDF remain unimplemented or untested. This is not S07 completion.

## S07 isolated browser preview

The S07 worker-only preview runs S02–S06 with explicit experimental template references. The Persian and English browser checks passed for the existing IRR fixture and three independent years. Guest and an existing non-finance user were denied. The report-enabled setting was turned on only for the disposable worker. S07 remains PARTIAL: actual EUR, native Excel, report print and PDF, non-admin finance and row-restricted users, and negative financial scenarios in the browser remain open. See `docs/s07-isolated-preview.md`.

## S07 follow-up: isolated outputs and access

The disposable preview now has an app-owned Frappe XLSX export and print page. Three-year numeric XLSX cells, browser print, and browser-generated PDF were checked. Frappe's configured Chrome PDF endpoint stalled on CDP DOM.enable and remains disabled. A temporary non-admin finance plus System Manager user passed, and an Account-restricted version was denied. Real EUR and the native Desk report print/export paths remain open. See `docs/s07-isolated-preview.md`.

## S08 finance preview permissions

The isolated S06 preview no longer reads the System Manager-only settings document to perform native account coverage. It explicitly marks semantic mapping as not evaluated. S04 and S05 keep their original default settings permission for callers that request that diagnostic. Disposable browser tests checked a finance user without System Manager and denied users with account or company restrictions. See `docs/s08-finance-preview-access.md`.

## S09: isolated report integration

The existing Eiva Semantic Balance Sheet now offers a guarded two-sided comparison mode on the disposable worker. It keeps the legacy semantic mode and rejects unsupported filters. Financial checks and browser evidence are in `docs/s09-integrated-balance-sheet.md`. Current/non-current categories, semantic-level evaluation in the new mode, EUR and server PDF remain open. This is not a production release.

## Stabilization 1 handoff

Recorded browser, native comparison, permission, Excel and print-preview evidence for the three existing Eiva reports in `docs/stabilization-1-existing-reports.md`. The observed report PDF route fails because `wkhtmltopdf` is unavailable. The quick verification could not run Ruff because the executable is missing. The interrupted combined finance test run had no final summary and is not counted as passing. Existing gaps remain open, including full filter coverage, direct browser drill-down clicks, semantic account mappings and production approval.

## Upgrade from main

Combined the demo with current `main` on `codex/eiva-cfo-main-upgrade`. The candidate preserves the native filter layout and the guarded two-sided view. On the marked worker, both code revisions migrated and the candidate built successfully. Six table fingerprints matched across migration and regression tests. The 13 host, 57 Item Coding and 60 finance tests passed. See `docs/eiva-main-upgrade.md` for the site scope and rollback.

## Company two-sided Balance Sheet

Added a reviewed profile per company with explicit current and non-current sections. The configured view requires complete coverage and native reconciliation. Cloud patched wkhtmltopdf produced verified native report PDFs. See docs/eiva-company-balance-sheet.md for evidence and the open HamersPlasma acceptance.

## Configured Balance Sheet closing baseline

Added a rollback-only comparison of the configured company report and raw native ERPNext output. It checks two years with a submitted and cancelled closing voucher, with and without a current-year loss. The report totals stay the same when 75 IRR moves between equity and unclosed prior-year profit. See docs/eiva-company-balance-sheet.md for the result table.

## Retained earnings disclosure

The company Balance Sheet profile now accepts explicit retained earnings equity accounts. The disclosure reads verified native account balances and does not change statement totals. The closing regression covers booked 75 IRR, zero after cancelling the synthetic closing voucher, and a -10 IRR debit balance. Native Persian Excel and PDF and permission checks passed. See docs/eiva-company-balance-sheet.md.
