# Session handoff

## Persian Desk, upgrade and Excel review

Verified all three report pages in authenticated Chromium on the existing isolated worker site with the Administrator language temporarily set to Persian. At a 1440 px viewport, the page direction was RTL, opening and closing Advanced Filters worked, and the translated Export Excel button opened the standard Frappe dialog with Excel selected. Fixed the ledger MultiSelectList initial default, which otherwise opened an error modal on the first report request. Restored the worker's settings and language afterward.

The native Excel path initially serialized Decimal amounts as text. The adapters now return numeric amounts after Decimal calculations. Generated and reopened three `.xlsx` files on the marked worker under the Accounts Manager role with Persian headers and numeric cells. The sample outputs in `/workspace/results` contain synthetic USD data. All 57 Item Coding integration tests passed on the upgraded marked worker. The recorded real Cloud migrations preserved fingerprints for Item, Item Group, allocation, Account and GL Entry rows. The update procedure uses the original Bench app ID `hamers_item_coding`; the app title is Eiva Persian Frappe.

## Three finance reports on the main Cloud site

Deployed `8e43bf4` to the existing main `hamers.localhost` with Frappe 16.65.0 and ERPNext 16.62.0. Verified a fresh database and files backup before migration. The protected backup and migration log are under `scratch/eiva-full-main-pre-migrate.7vQTrNIj`. Company, Account, GL Entry, Item, Item Group and HPI Code Allocation rows had identical fingerprints before and after. Restored the existing port 3000 web service.

The authenticated Desk check opened all three reports, loaded their filters and confirmed an HTTP 403 while the setting was off. The evidence script returned HTTP 200. With an in-memory enable override in a read-only transaction, the installed Trial Balance and ledgers both showed QA-T01 turnover of USD 1,205,000,000 per side. The Balance Sheet reconciliation difference was zero. The persisted reporting switch is off.

On the existing marked worker, migrated the settings and reports and used posted Journal Entries, an actual cancel and a temporary Accounts Manager role in a rollback transaction. Trial Balance returned 50 debit and credit in an exact source series range and excluded unrelated opening. The cash ledger returned 160 opening, 50 debit and 10 credit, with three source postings. Analytical evidence returned the one expected posting for the combined series and Cost Center selection. Native Balance Sheet showed assets 200, equity 160 and profit 40. The cash-only analytical report showed an imbalance of 200. All three native CSV exports and 11 finance unit tests passed.

Live activation, approved IRR mapping, cross-DocType official numbering, and validation at production volume remain pending. The initial limits are documented in the [Persian user guide](docs/eiva-cfo-guide.fa.md). For exact analytical source checks rerun `/workspace/scratch/eiva-full-worker.py` with Bench Python from the marked worker `sites` directory. Do not run that script on the main site.

## Cloud deployment of Eiva Trial Balance

Deployed `888fa99` to the existing `hamers.localhost` on the main Cloud Bench (MariaDB port 13306). Frappe 16.65.0 and ERPNext 16.62.0 remained in place. The database and site files backup passed archive, SQL completion and checksum checks before migration. The protected backup and migration log are under the Cloud workspace path `scratch/eiva-main-pre-migrate-888fa99.h31AHihD`.

Ran `python -B -m frappe.utils.bench_helper frappe --site hamers.localhost migrate --skip-search-index` with Bench Python from `sites`. The new module and Script Report registered. Compared complete row fingerprints before and after for Company (2), Account (197), GL Entry (14), Item (51), Item Group (40) and HPI Code Allocation (53). All matched. The `Eiva Persian Frappe` app title and original app identity resolved from the installed hooks. The Cloud Desk web service responded on port 3000.

An authenticated Chromium session reached Desk, opened the settings with its unchecked switch and loaded the five report levels. An authenticated report request while off returned HTTP 403. In a separate read-only Bench session, substituted only the enabled value in memory and ran the actual installed report on QA-T01. Both sides reconciled to USD 1,205,000,000 as uncovered. The stored switch remained off and the approved mapping stayed empty. Live activation and finance acceptance using the IRR company remain pending.

## Eiva title and semantic Trial Balance

The title from the installed app hooks is `Eiva Persian Frappe`. The Bench and package ID remains `hamers_item_coding`. The `Eiva Semantic Trial Balance` Script Report accepts company, fiscal year, dates, account level and native Finance Book and closing controls. An administrator configures the explicit account links in `Eiva CFO Reporting Settings`. The report defaults to off. Account or ledger row restrictions and unsupported custom source permission rules deny execution before aggregation. Voucher, dimension and drilldown features belong to later slices.

On the main Cloud site's existing QA-T01 company, an explicit read-only test used the real native ledger and mocked only the new report/settings metadata. All USD 1,205,000,000 of debit and credit turnover reconciled as uncovered. No migration ran on the main Cloud database.

Backed up and migrated the existing marked `/workspace/hamers-import-worker` site against its separate MariaDB instance on port 13317. From its `sites` directory, ran Bench Python with `-m frappe.utils.bench_helper frappe --site hamers.localhost migrate --skip-search-index`. Frappe registered the module, settings and report. On this disposable site, `/workspace/scratch/eiva-trial-balance-worker.py` used the standard report runner and CSV export, with a temporary role and an ERPNext Journal Entry in a rollback transaction. A user without a report role was denied. With Accounts Manager the mapped debit and the uncovered credit each matched USD 17. CSV completed. Turning reporting off denied export. All code focused tests and fast checks passed. Browser rendering and production role acceptance remain unverified.

## CFO Reporting foundation, 2026-12-24

The approved structure uses one Frappe app with two components. The app ID remains `hamers_item_coding`. Frappe discovers `Eiva CFO Reporting` from `modules.txt`, and its Python package is `hamers_item_coding.eiva_cfo_reporting`. Site migration and report registration are pending.

Reused the DB and Redis containers for `/workspace/.hamers-cloud/bench`. An explicit read-only transaction on `hamers.localhost` confirmed Frappe 16.65.0, ERPNext 16.62.0 and Hamers 1.2.0. Hamers Cloud Development and QA-T01 are both USD companies. They have 97 and 100 Account records, respectively, and no account numbers. QA-T01 has 14 GL rows, of which 10 are active. There are six enabled system users excluding built-ins, no Accounting Dimension records, no Account/GL custom fields, and no installed Persian Calendar or `hamerz_eoms` app. This site supports technical comparison with synthetic data. Finance acceptance for the IRR company in the requirements remains unverified.

The read-only Trial Balance smoke used Administrator for the QA-T01 fiscal year. It returned six posting accounts. With no approved level mapping, all six were uncovered and the full USD 1,205,000,000 debit and credit turnover reconciled separately. User access was outside this smoke check. Five finance unit tests, 13 host Harness tests and `./scripts/verify.sh fast` passed. The tracked integration pin remains 16.61.0. For the Cloud pair run `scripts/harness/site_smoke.py` from Bench `sites` with `hamers.localhost hamers_item_coding 16.65.0 16.62.0` as arguments. The full migration and mutation suite still requires a separate authorized disposable site.

Next feature (`feat-019`): native Desk Trial Balance with the site setting off by default, authorization before aggregation, and explicit coverage output. Establish the approved mapping input contract before enabling named account levels on business data. Verify report execution, exports and the off switch with non-Administrator roles. Keep global voucher numbering and the treasury category gated until their definitions are agreed.

## Explicitly mapped Attribute concurrency, 2026-12-13

**Pass for the three requested mapped cases; no application code change was
needed.** At test start, the checkout was `main`, commit
`526d3f54c6e7c70466fe3e5642393f629e0f318b`, with the existing unmapped
concurrency handoff changes committed locally and no working-tree edits. The
Bench reported installed Hamers 1.2.0 at
`526d3f54c6e7c70466fe3e5642393f629e0f318b`; this commit adds documentation
only, so the app source matches `3f077989468800db5315a166dcaf8d8b5e8f5fcd`.
Frappe was 16.65.0
(`314dec450f578db4f4cd1987b152563648b32010`) and ERPNext 16.62.0
(`76df2a3f07707d8741862b28f2dfa18078763580`). The site
`hamers.localhost` has marker `{"app":"hamers_item_coding","disposable":true}`.

Fixtures explicitly mapped a synthetic native Item Attribute to Decimal
Hamers specification `size`. Each started with an existing Variant whose
native value was `2`, mapped specification was `2`, and stored signature
matched recomputation. Native values `1`, `2`, and `5` were configured. The
tests attempted to rename `2` to `3`, which deliberately conflicts with the
stored mapped specification `2`. Two spawned Frappe processes used separate
MariaDB sessions. One-second `innodb_lock_wait_timeout` was set on the
contending session. For Attribute-first cases, a test-only in-memory wrapper
paused the normal `Item Attribute.on_update` signature inspection after it
acquired coding-type and affected-Item locks; no application file was edited.

| Order | Exact outcomes and timings | State and retry |
| --- | --- | --- |
| Mapped Attribute edit first; ordinary Item insert, prefix `981004` | The Item insert waited 1.183 s and failed with `QueryTimeoutError: (1205, 'Lock wait timeout exceeded; try restarting transaction')`. After releasing the pause, Attribute save failed with `ValidationError: Resolve mapped specification or duplicate conflicts before updating signatures.` (1.764 s total). | Attribute transaction rolled back the attempted rename; native values stayed `[1,2,5]`, existing Variant `9810040002` retained native `2` / size `2`, and Items / allocations / counter stayed 2/2/2. One Item retry succeeded as `9810040003` in 0.023 s; final Items / Issued allocations / counter were 3/3/3. |
| Mapped Attribute edit first; native Variant creation, prefix `981005` | Native Variant insertion waited 1.203 s and failed with `QueryTimeoutError: (1205, 'Lock wait timeout exceeded; try restarting transaction')`. Attribute save then failed with the same mapped-conflict `ValidationError` (1.731 s total). | Rename rolled back; native values stayed `[1,2,5]`, existing Variant retained native `2` / size `2`, and Items / allocations / counter stayed 2/2/2. One retry through Hamers' ERPNext `create_variant` adapter succeeded as `9810050003` with native `5` / size `5` in 0.042 s; final Items / Issued allocations / counter were 3/3/3. |
| Native Variant insert first; mapped Attribute edit competes, prefix `981006` | Variant `9810060003` was inserted at native `5` / size `5` and held the transaction; Attribute edit failed after 1.207 s with `QueryTimeoutError: (1205, 'Lock wait timeout exceeded; try restarting transaction')`. Variant committed in 1.664 s. | After the first failed Attribute attempt, the stored native value remained `2`, size remained `2`, and Items / allocations / counter were 3/3/3. Retrying Attribute save once after Variant commit failed in 0.018 s with `ValidationError: Resolve mapped specification or duplicate conflicts before updating signatures.` It rolled back; final native values remained `[1,2,5]`, both Variants remained mapped consistently, and all existing/new codes and allocations remained intact. |

The rejected attempts left no partial Item, allocation, or counter increment.
All final stored signatures matched `technical_signature` recomputation, were
unique, and no existing Item Code changed. The mapping guard deliberately
rejects an Attribute rename while it would contradict an existing mapped
specification; after the competing Variant has committed, the retry is still
rejected for the same reason. An operator must resolve/reconcile mapped values
explicitly before such a rename can be accepted. This is consistent with the
reviewed conflict workflow. Exact per-Item snapshots and results are in
`/tmp/mapped_attribute_race_results.json`; the temporary two-session runner is
`/tmp/mapped_attribute_race.py`.

Commands:

```sh
cd /workspace/.hamers-cloud/bench
source /workspace/.hamers-cloud/bin/bench-env
bench version
bench --site hamers.localhost list-apps
cat sites/hamers.localhost/.agent-harness-disposable.json
cd sites
/workspace/.hamers-cloud/bench/env/bin/python /tmp/mapped_attribute_race.py
```

The run covered mapped Attribute-first contention against ordinary Item
insertion and native Variant insertion, plus native Variant-first contention
against Attribute edit. It did not test a reconciled explicit specification
change in the same transaction, queue-based multiple Variant creation, or
capacity near `MAX_VARIANTS`. The application limit remains 500. No worker,
production site, push, merge, or deployment was involved.

## Native Attribute concurrency follow-up, 2026-12-13

**Pass for both additional orderings.** No application code changed. Checkout
`main` was at `3f077989468800db5315a166dcaf8d8b5e8f5fcd`; the only local edit
before testing was this handoff section, preserved from the previous attempt.
The marked disposable site was `hamers.localhost`
(`.agent-harness-disposable.json` contains `"disposable":true`). Bench reported
Hamers 1.2.0 (`3f077989468800db5315a166dcaf8d8b5e8f5fcd`), Frappe 16.65.0
(`314dec450f578db4f4cd1987b152563648b32010`), and ERPNext 16.62.0
(`76df2a3f07707d8741862b28f2dfa18078763580`). MariaDB and Redis were started
with `/workspace/.hamers-cloud/bin/start-services`; `bench --site
hamers.localhost list-apps` then confirmed the installed app and versions.

Used two independent spawned Python processes/connections per case. The
Attribute process renamed native value `2` to `3`, completed the Item Attribute
save and its signature hook, then held the transaction open. The competing
process set `innodb_lock_wait_timeout=1` and attempted Item insertion or
ERPNext native Variant creation followed by Item insertion. Both contenders
waited on the coding-type lock and failed with exact error `(1205, 'Lock wait
timeout exceeded; try restarting transaction')`. After the Attribute
transaction committed, each failed operation was retried once from a fresh
transaction and succeeded. Attribute value `5` remained an allowed value for
the new Variant. The Hamers `size` specification was an explicit synthetic
value on each Item; the renamed native Attribute was intentionally unmapped,
matching the scope of `test_stage2_native_value_change_updates_signatures`.

| Case / prefix | Lock order, result, duration | State and retry |
| --- | --- | --- |
| Ordinary Item insert, `980005` | Attribute edit saved and held its transaction first. Item insert waited 1.189 s and failed with `QueryTimeoutError` 1205. Attribute transaction committed in 1.837 s. | After the rejected attempt: native values `[1,3,5]`; existing Variant `9800050002` had native value `3`, size `1`, and a signature equal to recomputation. Items/allocations/counter remained 2/2/2. Retry committed once as `9800050003` in 0.020 s; final Items/Issued allocations/counter were 3/3/3. Existing Item Codes stayed unchanged. |
| Native Variant insert, `980006` | Attribute edit saved and held its transaction first. ERPNext native `create_variant` plus Item insert waited 1.127 s and failed with `QueryTimeoutError` 1205. Attribute transaction committed in 1.674 s. | After the rejected attempt: native values `[1,3,5]`; existing Variant `9800060002` had native value `3`, size `1`, and a signature equal to recomputation. Items/allocations/counter remained 2/2/2. Retry created one Variant `9800060003` at native value `5`, size `2`, in 0.050 s; final Items/Issued allocations/counter were 3/3/3. Existing Item Codes stayed unchanged. |

For both cases, the first failure left no partial Item or allocation. After
retry, each successful new Item had one Issued allocation; all stored
signatures matched `technical_signature` recomputation, signatures were
unique, and no existing code changed. Snapshots include the native Attribute
values, Variant values, Hamers specification values, signatures, Item Codes,
allocation states, and Series counter. Exact JSON evidence is in
`/tmp/attribute_race_results.json`; the temporary two-session runner is
`/tmp/attribute_race.py`.

Commands:

```sh
/workspace/.hamers-cloud/bin/start-services
cd /workspace/.hamers-cloud/bench
source /workspace/.hamers-cloud/bin/bench-env
bench version
bench --site hamers.localhost list-apps
cd sites
/workspace/.hamers-cloud/bench/env/bin/python /tmp/attribute_race.py
```

An initial harness attempt was discarded: its fixture selected a duplicate
Attribute value and the timeout setting was missing. The final run used fresh
prefixes `980005` and `980006` with the corrected coordination and one-second
lock timeout. `MAX_VARIANTS = 500` was not changed. The previous opposite
ordering remains as recorded below: Item save held the coding-type lock and
the competing Attribute edit timed out after 3.35 s; both transactions rolled
back. This follow-up covers Attribute-first ordering for Item insert and
native Variant insert, but not concurrent multiple-Variant queue processing or
a workload near the 500-Variant limit. The site was a disposable development
environment, not a production benchmark.

## HPI Catalog Baseline Import in Desk, 2026-12-12

**Pass for the requested authorized and unauthorized cases.** Tested the
marked disposable site `hamers.localhost` with synthetic fixtures only. The
checkout was on branch `work`, clean before this documentation update, at
Hamers Item Coding 1.2.0 commit `d643ad2f3994da498385fba951be8b7665b9cea2`.
Installed versions were Frappe 16.65.0
(`314dec450f578db4f4cd1987b152563648b32010`) and ERPNext 16.62.0
(`76df2a3f07707d8741862b28f2dfa18078763580`). The site marker identified it
as disposable. No application code or live Sheet was changed.

The authorized non-Administrator user
`catalog-baseline-authorized-20261212@example.test` had System Manager, Item
Manager, and Stock User roles. The unauthorized non-Administrator user
`catalog-baseline-unauthorized-20261212@example.test` had Item Manager and
Stock User roles, without System Manager. The authorized user could open and
apply HPI Catalog Baseline Import rows; the unauthorized user could not read
the staged record, did not see its Preview Baseline action, and was denied by
the underlying Apply method. The unauthorized Apply response was HTTP 403;
the captured prefix, Item, allocation, and counter state was unchanged.

Created the synthetic family and two leaves through native Item Group Desk
forms. Through the normal Data Import workflow, attached and imported a
seven-row CSV into HPI Catalog Baseline Import. Data Import
`HPI Catalog Baseline Import Import on 2026-12-12 05:28:35.474361` finished
with status **Success**, payload count 7, and seven successful Data Import Log
entries with empty message arrays. The leading-zero prefix stayed text as
`000731`. An authorized Desk user reviewed its initial preview and applied
the baseline. The imported initial row stored an audit snapshot with the
actor, evidence text, prior state (`null`), approved ownership, retirement
state, and prior counter.

The initial catalog action and subsequent guards/retries were observed in the
normal Desk form:

| Desk case | Result and exact message | Persisted state |
| --- | --- | --- |
| Initial prefix `000731`, family/Leaf A, floor 0 | **Pass.** Preview `Ready`; Apply displayed “Approved baseline applied; ownership and allocation history were preserved.” | Prefix remained `000731`, active, owned by the synthetic family/Leaf A, floor 0. Preview did not change state. |
| Issuance control | **Pass.** Created coding type `000731` through Desk and completed its migration. A normal Item form save created `0007310001`. | One Item, one `Issued` allocation, Series counter 1. |
| Safe floor increase 0 → 5 | **Pass.** Preview `Ready`, showed counter 1; Apply displayed the success message above. | Prefix and coding type floor became 5; counter advanced 1 → 5. Item `0007310001` and its allocation were unchanged. Audit records actor, evidence, before/after floor and `counter_before=1`. |
| Stale preview | **Pass.** After preview, edited the staged evidence in Desk, then attempted Apply with the old revision. HTTP 417 displayed “The row or catalog changed. Preview again.” | No catalog, coding type, Item, allocation, or counter change across the stale request. A fresh preview and apply then succeeded. |
| Protected floor reduction 5 → 4 | **Pass.** Preview showed `Rejected`: “The protected historical floor cannot be lowered.” | State unchanged. Corrected the staged row in Desk to floor 5, previewed again, and applied successfully. Audit recorded the authorized actor and `counter_before=5`; counter remained 5. |
| Reassignment after issuance | **Pass.** With `000731` already assigned to Leaf A and an issued Item, previewing a proposed Leaf B reassignment showed `Rejected`: “The prefix is already assigned to a different parent or leaf.” | Prefix ownership, Item, allocation, and counter were unchanged. The staged row was subsequently reused for the separately captured floor-reduction correction/retry. |
| Retire prefix `000732` | **Pass.** Preview `Ready`; Apply displayed “Approved baseline applied; ownership and allocation history were preserved.” | Prefix assigned to the synthetic family/Leaf B with floor 0 and `retired=1`; audit captured actor, before/after and evidence. No coding type, Item, allocation, or Series counter was created for it. |
| Reactivate retired `000732` | **Pass.** Preview showed `Rejected`: “A retired prefix cannot be reactivated through import.” | Prefix stayed retired and owned by Leaf B; no Item, allocation, type, or counter was created. |
| Unauthorized Apply | **Pass.** Form read returned HTTP 403, action was hidden, underlying `hamers_item_coding.catalog_baseline_import.apply` returned HTTP 403. | No catalog, Item, allocation, or counter changes. |

Final synthetic state: `000731` is active at family/Leaf A, floor 5, with
coding type `000731`, Item `0007310001`, one Issued allocation, and counter 5.
`000732` is retired at family/Leaf B, floor 0, with no coding type, Item,
allocation, or counter. `000733` remains unassigned; its restricted staged row
remains unapplied. Applied rows include the initial baseline, floor increase,
the corrected floor row, and retirement. Reassignment and reactivation
rejections were previews and did not mutate the catalog. All captured audit
snapshots name the authorized operator and preserve the evidence string.

Reproduction used the release and testing instructions in `docs/release.md`
and `docs/testing.md`, then these environment commands from the disposable
Bench:

```sh
/workspace/.hamers-cloud/bin/start-services
cd /workspace/.hamers-cloud/bench
source /workspace/.hamers-cloud/bin/bench-env
bench version
bench --site hamers.localhost list-apps
bench --site hamers.localhost serve --port 3000 --noreload
python /workspace/hamers-catalog-baseline/create_groups.py
python /workspace/hamers-catalog-baseline/stage_import.py
python /workspace/hamers-catalog-baseline/start_import.py
python /workspace/hamers-catalog-baseline/apply_initial.py
python /workspace/hamers-catalog-baseline/create_type_item.py
python /workspace/hamers-catalog-baseline/test_floor_and_stale.py
python /workspace/hamers-catalog-baseline/capture_pending_guards.py
python /workspace/hamers-catalog-baseline/capture_floor_retry.py
python /workspace/hamers-catalog-baseline/state.py
```

The Python scripts use Chromium against the Desk on port 3000 and keep
credentials in a mode-0600 fixture file outside the repository. State
snapshots query the disposable database for Item Groups, prefixes, coding
types, Items, HPI Code Allocations, Series counters, staging audit snapshots,
and Data Import logs. Browser captures and machine-readable evidence are in
`/workspace/hamers-catalog-baseline/`; no credentials are tracked here.

## Direct specification synchronization fix, 2026-12-10

Fixed the Desk dialog's missing `coding_type` argument in the checkout based on
`1d9f3fb439eebbac0ccd1ff09b0f3b14cbea5f81` on branch `work`. The dialog now
adds the current form's coding type to the values used by Preview; the Apply
callback reuses those same arguments. Server permission checks and validation
were unchanged, as was HPI Specification Import. Hamers Item Coding is 1.2.0;
the marked disposable `hamers.localhost` has Frappe 16.65.0
(`314dec450f578db4f4cd1987b152563648b32010`) and ERPNext 16.62.0
(`76df2a3f07707d8741862b28f2dfa18078763580`).
The fix and evidence were committed locally as
`389a264cce88fd7a286332df463738396464b1ca` on `work`.

The focused regression test calls the Preview endpoint with `coding_type`,
checks the report, and verifies Guest is denied on Preview and Apply. It
passed. The complete app module passed 57/57 tests. The authorized Desk user
(`spec-desk-allow-995@example.test`, System Manager, Item Manager, Stock User)
and restricted user (`spec-desk-deny-995@example.test`, Item Manager, Stock
User) used separate Chromium contexts on the normal coding-type form.

| Desk case | Result |
| --- | --- |
| Authorized Preview | **Pass, HTTP 200.** The rendered report showed 3 affected Items, no item value changes, one meaning change from empty to `direct_desk_fix_regression`, no incomplete values, and no blocking errors. |
| Authorized Apply | **Pass, HTTP 200.** The dialog applied the preview and the saved specification row had meaning key `direct_desk_fix_regression`. |
| Restricted action | **Pass.** The synchronization button was hidden. Direct Preview and Apply requests both returned HTTP 403, `frappe.exceptions.PermissionError`. |

The exact preview report was:

```json
{
  "Affected Items": 3,
  "Changes": [],
  "Meaning changes": [
    {"key": "size", "before": "", "after": "direct_desk_fix_regression"}
  ],
  "Missing Required Values": [],
  "Blocking Errors": []
}
```

The before/after snapshots had the same five Items (`9950010001`,
`9950010002`, `9950010003`, `9950030001`, `9950040001`), seven allocation
records, native mapping `Synthetic Desk Native Size 995`, and counters
`995001=3`, `995002=2`, `995003=1`, `995004=1`. Preview changed no state.
Apply changed only the synthetic meaning key. The restricted Preview and Apply
requests changed no captured state. Browser automation and JSON snapshots are
in `/workspace/hamers-spec-desk/direct-fix-desk.json`; the rendered Preview
capture is `/workspace/hamers-spec-desk/direct-fix-preview.png`.

Checks and commands:

- `UV_CACHE_DIR=/tmp/hamers-uv-cache uv venv --python /usr/bin/python3 /tmp/hamers-fix-check`
  and `UV_CACHE_DIR=/tmp/hamers-uv-cache uv pip install --python /tmp/hamers-fix-check/bin/python -r requirements-dev.txt`
  installed Ruff outside the checkout. `PATH=/tmp/hamers-fix-check/bin:$PATH ./init.sh`
  passed.
- `PATH=/tmp/hamers-fix-check/bin:$PATH ./scripts/verify.sh fast` passed at
  100/100. `PATH=/tmp/hamers-fix-check/bin:$PATH python -B -m unittest
  discover -s tests -v` passed 13 tests.
- On the marked site, `bench --site hamers.localhost run-tests --module
  hamers_item_coding.test_item_coding --test
  test_specification_migration_preview_endpoint_requires_coding_type_and_permission`
  passed; the same module command without `--test` passed all 57 tests.
- `python3 /workspace/hamers-spec-desk/verify_direct_fix.py` passed the real
  Desk Preview, Apply, and restricted-user checks.
- `bench build --app hamers_item_coding` linked and built the app JavaScript,
  then exited with the unrelated Frappe page-island error `Rolldown failed to
  resolve import "@framework/ui/island"`. The rebuilt Desk dialog loaded and
  passed in Chromium.
- The tracked integration check remains pinned to Frappe/ERPNext 16.61.0. With
  `FRAPPE_BENCH=/workspace/.hamers-cloud/bench`, it stopped because this
  disposable Bench has Frappe 16.65.0. App tests and Desk checks above ran on
  the actual installed versions.

## Specification workflows in Desk, 2026-12-10

Tested Hamers Item Coding 1.2.0 at `0746ab6` on `work`, Frappe 16.65.0
(`314dec450f578db4f4cd1987b152563648b32010`), and ERPNext 16.62.0
(`76df2a3f07707d8741862b28f2dfa18078763580`) on marked disposable
`hamers.localhost`. Used synthetic fixtures and separate Chromium sessions.
The authorized operator had System Manager, Item Manager, and Stock User.
The restricted operator had Item Manager and Stock User, and could write the
source Items. Both were non-Administrator users.

| Operation | Authorized result | Restricted or stale result |
| --- | --- | --- |
| Synchronize Item Specifications on an existing type | **Fail.** Preview returned HTTP 500 before offering Apply, both before and after the conflict was resolved. | **Pass.** The action was hidden and a browser-session apply request returned HTTP 403. |
| HPI Specification Import, Change `size.native_attribute` | **Pass.** Preview showed both values. Apply rejected the conflict, then succeeded after explicit resolution and a fresh preview. | **Pass.** Reading the staged record and calling Apply returned HTTP 403. |
| Resolve Variant Specification | **Pass.** Desk saved the reviewed native value and recorded the old value, new value, attribute, and reason in the Item comment. | **Pass.** Restricted user had no button and the action returned HTTP 403. Resubmitting stale values in the authorized dialog returned HTTP 417. |
| Move Diameter to Width | **Pass.** Preview left Width blank. Entered and confirmed Width 9 mm. Desk opened the new Item and recorded the move audit. | **Pass.** No button. Preview and confirmation returned HTTP 403. |
| Move Diameter to Outside Diameter, approved same meaning | **Pass.** Preview carried 11 mm across different keys. Reviewed the carried value and confirmed the move. | **Pass.** No button. Preview and confirmation returned HTTP 403. |

The synchronization call returned
`TypeError: preview() missing 1 required positional argument: 'coding_type'`.
The dialog sends the proposed definitions and factors without the coding type.
It displayed no application message or Apply action. The existing mapping
and specifications stayed intact. The documented staging route worked in Desk.

HPI Specification Import row `k9cvi4jqhj` on coding type `995001` proposed
`{"native_attribute":"Synthetic Desk Native Size 995"}` for `size`. Preview
reported Item `9950010003`, native value `3`, and specification value `1`.
Apply stored status `Rejected` and displayed “Resolve all invalid values and
duplicate specifications before applying.” The value stayed `1`, the mapping
stayed empty, and counter `995001` stayed at 3 with the same allocations.
After review and explicit resolution to `3`, a fresh preview and apply stored
status `Applied`, linked `size` to `Synthetic Desk Native Size 995`, and
displayed “The specification and affected Items were synchronized.” Applying
the mapping preserved the now-agreeing values, allocations, and counter.

For the first resolution, Item `9950010002` had a Hamers value of `1` and a
native value of `2`. Desk displayed “Specification updated. Preview the
mapping again.” The saved Item held `2` on both fields. Its comment was
“Variant specification size reconciled from 1 to 2 using Synthetic Desk
Native Size 995. Reason: Synthetic reviewed native value”. The stale
submission displayed “The values changed or the native value is empty.
Refresh and review again.” It added no comment and changed no recorded state.

Each move preview and restricted confirmation preserved the original Item,
allocation records, audits, and destination counter at 0. The authorized
operator entered a reason and confirmed the checkbox for reviewing destination
values and external references. Desk showed “Review for the destination” next
to the blank Width field, and “Carried from the current Item” next to the
prefilled Outside Diameter field.

| Source → destination code | Saved destination and audit values | Destination counter |
| --- | --- | --- |
| `9950020001` → `9950030001` | Width 9 mm. Audit `3223e0dbe71c4fe892fc3aa5b342888c` records Diameter 8 mm → Width 9 mm, the operator, and reason “Reviewed synthetic width”. | 0 → 1 |
| `9950020002` → `9950040001` | Outside Diameter 11 mm. Audit `f1d35c252e3e43b5b2273d3a2c371f6a` records Diameter 11 mm → Outside Diameter 11 mm, the operator, and reason “Reviewed synthetic control”. | 0 → 1 |

The original codes retained their Issued allocations and both new codes had
one Issued allocation. The source prefix counter stayed at 2. The old Item
codes no longer resolved to Item rows. Restricted action requests displayed
“You do not have enough permissions to access this resource. Please contact
your manager to get access.”

To reproduce, use a mapped-attribute candidate with a contradictory saved
Variant, and two standalone non-stock Diameter Items with a shared approved
meaning only on the Outside Diameter destination. From the coding type use
Synchronize Item Specifications to reproduce the Preview error, then stage
the same change through HPI Specification Import. Preview and try Apply,
resolve both reviewed values through the coding type action, then preview and
apply again. From each standalone Item use Move to Item Group and Preview Move.
Compare Items, allocations, and destination counters before preview, after
restricted confirmation, and after authorized confirmation. Browser evidence
and state snapshots are in `/workspace/hamers-spec-desk`.

## Persian duplicate Item warning in Desk, 2026-12-10

**Pass for both roles.** Tested Hamers Item Coding 1.2.0 at
`48f007d` (`work`), which contains translation fix
`f7af16d6b943269462adee1f7783a2ec973b52ab`.
The marked disposable `hamers.localhost` site ran Frappe 16.65.0
(`314dec450f578db4f4cd1987b152563648b32010`) and ERPNext 16.62.0
(`76df2a3f07707d8741862b28f2dfa18078763580`). The repository was accessible,
the site ping returned HTTP 200, and Chromium rendered the login form.

The synthetic coding type used prefix `996001` with a required decimal
specification named Probe Size. The matching Item `9960010001` had
`17.625 mm` and belonged to Administrator. Two non-Administrator System Users
used separate Chromium contexts with Desk language `fa`. Both roles allowed
Item creation. User A had Item read permission. User B had owner-only Item read
permission. Their authenticated reads of the matching Item returned HTTP 200
and HTTP 403, respectively.

| User | Result | Display and link | Items / allocations / prefix counter |
| --- | --- | --- | --- |
| A | Pass, HTTP 417 | Detailed Persian warning with matching specifications and one link. The click opened Item `9960010001`. | 2 / 2 / 2 → 2 / 2 / 2 |
| B | Pass, HTTP 417 | Generic Persian warning with no Item Code, link, or matching specifications. | 2 / 2 / 2 → 2 / 2 / 2 |

Exact User A warning:

> کالایی با همین مشخصات فنی از قبل وجود دارد. کالای موجود: 9960010001. مشخصات منطبق: Probe Size: 17.625 mm

Exact User B warning:

> کالایی با همین مشخصات فنی از قبل وجود دارد.

The link targeted `/desk/item/9960010001` and opened
`/desk/stock/item/9960010001#details`. Before taking either duplicate baseline,
User B saved `29.375 mm` on the normal Item form and could read the resulting
Item `9960010002`. That control raised Item count, Issued allocation count, and
the prefix counter from 1 / 1 / 1 to 2 / 2 / 2. Both duplicate forms stayed
unsaved. The before and after snapshots for each attempt contained only
Items `9960010001` and `9960010002` and their two Issued allocations.

To reproduce, create an active synthetic coding type and a coded Item owned by
Administrator. Give two Persian Desk users Item create permission and access
to the coding type, Item Group, and UOM. Give one user Item read permission and
the other user owner-only Item read permission. Confirm the read difference.
Sign in to each account in a separate browser context. From a new Item form,
save a different value as the restricted user. Then record the prefix state,
enter the existing value on a new Item form, and click Save. Repeat for the
other user. Capture the modal, follow the detailed warning link, and compare
the two stored states for each attempt. Browser evidence and JSON snapshots
are in `/workspace/hamers-desk-verification`.

## Data Import worker retry, 2026-12-10

**Pass.** App commit `f7af16d6b943269462adee1f7783a2ec973b52ab` on
`work` (Hamers 1.2.0), Frappe 16.65.0
(`314dec450f578db4f4cd1987b152563648b32010`), and ERPNext 16.62.0
(`76df2a3f07707d8741862b28f2dfa18078763580`).

The marked `hamers.localhost` site used a restored disposable database on port
13317 and fresh Redis on port 16389 in `/workspace/hamers-import-worker`.
The operator `worker-import-997001@example.test` had System Manager and Item
Manager roles. Authentication, Item create/import permissions, Data Import
ownership, and the queued job's user were verified. Developer mode was off.
The site's scheduler flag permitted imports. No scheduler process ran. The
synthetic operator setup queued a contact-creation job. It was identified and
canceled before starting either worker. Each burst worker saw exactly one
verified Data Import job on the isolated default queue. Each queue drained,
the worker logged `Job OK`, and RQ recorded `finished`.

The setup template `9970010001` already had one Item, one Issued allocation,
and a prefix counter of 1. The active synthetic prefix `997001` had a
completed coding type mapping the native `Worker Size 997001` attribute to
the Hamers `size` decimal specification. The Data Import record was
`Item Import on 2026-12-10 07:45:48.436636`.

| Run | Data Import status and row logs | Total Items / allocations / prefix counter |
| --- | --- | --- |
| Original | Partial Success. Line 2 succeeded as `9970010002`. Line 3 failed without a document name. | 1 / 1 / 1 → 2 / 2 / 2 |
| Retry | Success. Line 2 retained its success log for `9970010002`. Line 3 succeeded as `9970010003`; the stale failure log was replaced. | 2 / 2 / 2 → 3 / 3 / 3 |

The exact failure message was “Specification Size conflicts with native Item
Attribute Worker Size 997001.” Both success logs had empty message arrays.
All three allocations were Issued and matched their Item codes. The two
imported Items belonged to the operator. The failed first attempt on line 3
left no Item, allocation, or serial gap.

To reproduce, create the mapped template and an operator on an isolated,
marked disposable site. Create an Item Data Import for Insert New Records
with two Variant rows. Give line 2 native/specification values `2/2` and line 3
values `3/1`. Attach the CSV and call the standard Start Import endpoint,
`frappe.core.doctype.data_import.data_import.form_start_import`, as the
operator. Confirm that the isolated default queue contains only that job and
run a Frappe worker with `--queue default --burst` from the Bench. Read the
Data Import status and `get_import_logs` output. Download Error Rows returned
only line 3. For the tested retry, keep the same Data Import record and
preserve both CSV rows in their original positions. Change line 3 to `3/3`,
replace the attachment, and call Start Import again. Repeat the queue
inspection, worker run, and Item, allocation, and Series checks. A
failed-only upload was unnecessary for this same-record retry.

This run used the authenticated server endpoints behind the Data Import
workflow. It did not verify the browser controls. The local run directory
contains the input CSVs, failed-row export, both worker logs, and before/after
JSON evidence.

## Persian duplicate warning fix, 2026-12-09

The full source string passed to `__()` by `duplicate_item_message` is now an
exact key in `hamers_item_coding/translations/fa.csv`. Removed the obsolete
partial `Existing Item` key; kept the generic duplicate sentence for the
permission-denied path. The regression test checks the full key and invokes
Frappe's translator for both the detailed and generic messages with `lang="fa"`.

On the marked disposable site with Frappe 16.65.0 / ERPNext 16.62.0:

- `bench --site lower_release_smoke_20261209 run-tests --module hamers_item_coding.test_item_coding --test test_duplicate_item_message_has_persian_translations` passed, including runtime checks via `frappe._(..., lang="fa")` for both detailed and generic strings.
- `bench --site lower_release_smoke_20261209 run-tests --module hamers_item_coding.test_item_coding --test test_duplicate_specifications_do_not_issue_code` passed, confirming the warning still has the Item link/specification details and duplicate allocation is rejected.
- `PATH=/tmp/hamers-release-check/bin:$PATH ./init.sh` passed (100/100); `git diff --check` and `python -m json.tool feature_list.json` passed.
- Desk localization under actual authorized and restricted roles was not tested.

No app runtime code or permissions changed. See the following release handoff for the existing production catalog and Desk/worker limitations.

## Release candidate 1.2.0 preparation, 2026-12-09

The user-supplied workbook `هامرزپلاسما - کدینگ نهایی کالا، انبار و واحدها ERPNext v16 (3).xlsx`
was inspected on this date. The `11. Item Group` export has 37 family rows and
139 leaf rows. An exact comparison of family order/titles, each leaf prefix,
parent and title, and all historical serial floors against
`hamers_item_coding/approved_prefixes.py` found zero differences in the current
branch and local `main` (`8fd2ef9`). No approved catalog code was edited. The
`13. مشخصات فنی کالا` tab lists 332 suggested definitions; app configuration
supports per-type staged Add/Change/Retire using HPI Specification Import, but
the workbook is not automatically converted or imported. The `14. Item` tab
has no populated rows, so no actual historical Item-code/Allocation conflicts
can be derived from the workbook. Production issuance remains gated on checking
the live site's Items, allocations and series against these floors.

Package version is 1.2.0. Stable Git tags confirmed from official remotes:
Frappe v16.65.0 (`314dec450f578db4f4cd1987b152563648b32010`) and ERPNext
v16.62.0 (`76df2a3f07707d8741862b28f2dfa18078763580`). The final acceptance
Bench used that exact pair and Python 3.14.10; app source was at the current
fix commit `5497f44610b53faa98ed74e06a5e3c867e59fede`.

| Gate | Result |
| --- | --- |
| Fresh app install | Pass: created `release_smoke_20261209b` with Frappe 16.64.0, ERPNext 16.62.0 and Hamers 1.2.0. |
| Framework upgrade and migration | Pass: upgraded the marked disposable site from Frappe 16.60.2 / ERPNext 16.61.0 to Frappe 16.65.0 / ERPNext 16.62.0; `bench --site lower_release_smoke_20261209 migrate` passed. |
| App suite, final code | Pass: `bench --site lower_release_smoke_20261209 run-tests --module hamers_item_coding.test_item_coding`, 56 tests in 67.734 seconds on Frappe 16.65.0 / ERPNext 16.62.0, app fix `5497f44610b53faa98ed74e06a5e3c867e59fede`. |
| Variant failure fix | Pass: native single and multiple Variant endpoints now derive mapped Hamers values from native attributes before save. Tests verify route overrides, duplicate rejection, explicit conflict rejection, Guest denial, and the queued multi-Variant path. Data Import insert/update conflicts still reject. |
| App asset build | Pass: `bench build --app hamers_item_coding` on the exact latest stable pair. |
| Fast harness | Pass: `PATH=/workspace/hamers-dev/stage1-tools/bin:$PATH ./scripts/verify.sh fast`, score 100/100. |
| Host tests | Pass: `python -B -m unittest discover -s tests -v`, 13 tests. |
| Earlier version observation | Before the fix, Frappe 16.60.2 / ERPNext 16.61.0 and 16.65.0 / 16.62.0 each showed the same two Variant test errors. The latest-pair full suite was rerun and passed after the fix. The older pair has not been rerun after the fix. |
| Initialization | Pass: installed the declared `requirements-dev.txt` in `/tmp/hamers-release-check`; `PATH=/tmp/hamers-release-check/bin:$PATH ./init.sh` passed. |
| Catalog baseline | Pass against supplied export for 37/139 names, order, owners and floors; no discrepancies. Historical Item tab empty, so live code-allocation reconciliation is outstanding. |
| Desk | Not tested in this release run. |

The direct Sheet export URL returned 401 and shared browser requested sign-in;
the supplied export was used instead. An initial new-site attempt without DB
credentials left a partial `release_smoke_20261209` site directory. It was not
forced, dropped or overwritten. The successful disposable is the `...09b` site.
The two earlier mapped-Variant errors were fixed with overrides for ERPNext's
native single and multiple Variant creation APIs. The single-Variant adapter
rewrites only the native endpoint's template-copied mapped values from the
selected Item Attributes; the normal Item save and Data Import validators
still reject contradictory input. The multiple-Variant adapter retains
ERPNext's duplicate lookup and queues its own worker for large combinations.
The latest stable pair passes all 56 tests. The older Frappe 16.60.2 /
ERPNext 16.61.0 pair has not yet been rerun after this code fix, so its current
behavior is unverified. The live user's exact ERPNext patch must be checked
before installation. Production issuance remains gated on live Item,
allocation and Series reconciliation. No production site or live catalog was
changed. Real Desk acceptance and normal background-worker Data Import
retry/log behavior remain unverified as recorded in the earlier handoff.

## Actionable duplicate Item validation, 2026-12-09

On `feat/variant-spec-alignment` based on `ad43f17`, duplicate technical
signature validation now identifies the readable existing Item by its Item
Code link and lists its saved, nonempty technical specifications. The operation
still fails through `frappe.throw`; users without read permission receive the
existing generic message, so Item details are not disclosed. User-facing source
strings use Frappe `__()` and Persian translations are in
`hamers_item_coding/translations/fa.csv`.

The marked disposable site uses Frappe 16.64.0, ERPNext 16.62.0 and app 1.1.0.
Both focused checks passed:

- `bench --site test_hamers_sprint1 run-tests --module hamers_item_coding.test_item_coding --test test_duplicate_specifications_do_not_issue_code`
- `bench --site test_hamers_sprint1 run-tests --module hamers_item_coding.test_item_coding --test test_duplicate_item_message_has_persian_translations`
- `PATH=/workspace/hamers-dev/stage1-tools/bin:$PATH ./scripts/verify.sh fast`
- `git diff --check` and `python -m compileall -q hamers_item_coding/item.py hamers_item_coding/test_item_coding.py`

`./init.sh` exited 1 because Ruff is unavailable in this environment. The full
app module was not rerun for this focused message change.

## Catalog baseline import, 2026-12-09

On `feat/variant-spec-alignment`, based on app commit
`1afac3b22bb7e860259f404b794b07cbaf57eec9`, the marked disposable
`test_hamers_sprint1` runs Frappe 16.64.0 (`d555933`), ERPNext 16.62.0
(`76df2a3`) and app 1.1.0. System Managers can import staging rows with
Frappe Data Import, then preview and apply them one at a time. Ownership,
retirement, serial floors, Item and allocation history are checked; applied
rows retain evidence and before/after snapshots. Rejected rows can be corrected
and previewed again. See `docs/hamers-development.md` for operator steps.

| Check | Result and evidence |
| --- | --- |
| Full app module | Pass: `bench --site test_hamers_sprint1 run-tests --module hamers_item_coding.test_item_coding`, 55 tests in 61.135s. The subsequent changes added assertions only; both affected tests were rerun. |
| Catalog tests | Pass: the same command with `--test test_catalog_baseline_staging_preserves_ownership_and_counter` and `--test test_catalog_baseline_retired_without_owner_remains_reserved` separately. Covers synthetic staging via native Importer, guest denial, stale token, retry, floor/counter, ownership, retirement, audit and leading-zero reservation. |
| Harness | Pass: `PATH=/workspace/hamers-dev/stage1-tools/bin:$PATH ./scripts/verify.sh fast` and `python -m unittest discover -s tests -v` (13 tests). |
| Static checks | Pass: `node --check hamers_item_coding/public/js/catalog_baseline_import.js` and `git diff --check`. |
| Real Desk | Blocked: browser/AT-SPI errors described in the historical review below; new catalog dialog also remains unverified in a real browser. |
| Worker | Unverified: the normal default-queue Data Import retry/log path remains open; no unrelated queued jobs were started. Native Importer in the catalog test is not a worker test. |

The earlier catalog gap below is historical: this change adds the missing
staged workflow. A conflicting historical allocation with missing or different
group ownership is rejected for separate review; it is not silently rewritten.
The Stage 1 Desk and Stage 2 concurrency/capacity limits described below remain.

## Final alignment review, 2026-12-09

Reviewed clean `feat/variant-spec-alignment` at
`15939b6c098900572a5e7c6fa6c6ea2b501265c0` against local `main`
(`8fd2ef94353882d88d0f7ff644d45a12bdaa2cd7`). The marked disposable
`test_hamers_sprint1` Bench runs Frappe 16.64.0
`d55593311f2767abf58c3ed588f69f0a24b249d8`, ERPNext 16.62.0
`76df2a3f07707d8741862b28f2dfa18078763580` and app 1.1.0.

| Check | Status | Evidence / limit |
| --- | --- | --- |
| Branch review | Pass with limits | Reviewed mapping, signature hooks, move, import and permissions against main; behavior changes and limits below. |
| Full app module | Pass | `bench --site test_hamers_sprint1 run-tests --module hamers_item_coding.test_item_coding`: 53 tests in 57.048 seconds, including the staged meaning-key import. |
| Harness | Pass | `PATH=/workspace/hamers-dev/stage1-tools/bin:$PATH ./init.sh` and `python3 -B -m unittest discover -s tests -v`: fast 100/100 and 13 host tests. |
| Semgrep baseline | Pass with existing findings | Frappe rules scanned the app at both main and head, using the same rules: 18 findings each, zero introduced and zero removed; findings are pre-existing. |
| Data Import worker retry | Pass with routing limit | An RQ worker consumed only a new empty isolated queue `hpi_alignment_review_20261209`; `frappe.utils.background_jobs.execute_job` ran Frappe's `data_import.start_import` for a synthetic Item update. The first execution produced Partial Success (one success, one mapped conflict). The corrected retry produced Success with two successful row logs, deleting the failed log; counter 875001 remained 3 and values were preserved as expected. This explicitly routed the real job to an isolated queue; `DataImport.start_import()`'s standard default-queue enqueue path was not exercised. Existing default/long jobs were not started. |
| Real Desk | Blocked | The 2026-12-09 browser attempt returned `Browser Use could not read requirements`; Chromium desktop fallback returned an unavailable AT-SPI provider on text entry. Authorized and unauthorized mapping, resolution and move dialogs remain unverified; API and JS checks are not substitutes. |
| Catalog baseline | Historical gap | At that review a supported operator import for approved `HPI Catalog Prefix` records was absent; the workflow above now addresses it. |
| Stage 2 concurrency / capacity | Limited | One contention interleaving tested. The 500-coded-Variant cap is protective; the one development-site timing below is not a production benchmark. |

Semgrep used Frappe rules at `81a6e3d47a328249e8ddf04c586e493dd5553002`:
`uvx semgrep scan --metrics=off --json --config /tmp/stage1-frappe-semgrep/rules hamers_item_coding`
was run from both the current checkout and a `git archive main` extraction.
The isolated worker command was `/workspace/hamers-dev/sprint1/env/bin/rq worker
--burst --url redis://127.0.0.1:16379/6 hpi_alignment_review_20261209` from
the Bench's `sites` directory, once for each manually enqueued job. Scripts
`/tmp/alignment_worker_prepare.py` and `/tmp/alignment_worker_retry.py` created
and retried the synthetic Data Import through Frappe's normal worker function;
they leave synthetic fixture updates and Data Import records on the marked site.

Catalog flow: the app's `approved_prefixes.py` is a snapshot of Sheet revision
155 from 2026-12-03; the `store_catalog_configuration` patch seeds missing
`HPI Catalog Prefix` rows with six-digit prefixes, parent/leaf names, serial
floors and retired status, without overwriting existing baseline rows. Native
Item Group Data Import creates the tree separately. `seed_types_from_item_groups`
can create coding types only when the tree matches a stored baseline. An
operator may create/import a new family and leaf and an HPI Item Coding Type
with FFF/SSS and approved floor, then reconcile and complete migration; the
synthetic `test_new_family_leaf_and_mapping_through_data_import` passed. No
live Sheet reconciliation was performed in this review. Existing baseline
ownership mismatches and historical counters block issuance pending evidence;
retired baseline prefixes reject assignment. At that review there was no authorized Desk/Data
Import workflow to add, retire or update `HPI Catalog Prefix` baseline rows:
its DocType exposes System Manager read/export only, while patch insertion is
internal. Thus an operator can configure a new unreserved type but cannot
import an updated Sheet baseline with reserved ownership, retired status and
floors as centrally enforced baseline records. `import_existing_catalog`
imports historical Items, not these baseline rows. No new importer was added.

The protective 500-coded-Variant limit is checked when a native Item Attribute
value is renamed and the signature hook inspects the affected Attribute, and
when its diagnostic/repair is invoked. It counts all coded Variants using that
Attribute, not only rows holding the changed value. Over 500, it raises
`More than 500 coded Variants use this attribute. Review this operation before
continuing.` The current safe response is to stop the value change and obtain
an appropriate migration/design review; there is no supported batching or
override that makes splitting the same rename safe. The 8.842-second timing for
500 synthetic Variants was one in-process development observation only.

Compatibility: Items without native mappings keep their normal specification
behavior. Existing specification snapshots and old move audits remain readable;
old audits have no destination snapshot. Existing move API callers must now
send every destination specification key, including explicit empty values.
Stage 2 rejects mapped contradictions rather than silently changing them. Real
Desk acceptance and default-queue scheduling remain unverified. Do not regard
the branch as fully accepted or deployed.

## Stage 3 review, 2026-12-09

Started from clean `feat/variant-spec-alignment` at
`5a5b3d2a32b7afc297363f97fee6f2ae520e3fab`; the marked disposable site ran
Frappe 16.64.0 (`d555933`), ERPNext 16.62.0 (`76df2a3`) and app 1.1.0.
Approved meaning keys on source and destination definitions explicitly authorize
value carry only if type, unit and destination choices also match. A missing or
different meaning leaves the destination blank; source labels, values and units
are included for review. The move confirmation must include every destination
key, and the Desk checkbox covers review of those values. New audits preserve
the confirmed destination rows; historical audits have no destination snapshot.
Meaning-key edits on an in-use type require specification synchronization or
staging, whose preview reports before/after keys. A source-definition change
invalidates an existing move preview.

On `test_hamers_sprint1`, migration succeeded and
`bench --site test_hamers_sprint1 run-tests --module hamers_item_coding.test_item_coding`
passed all 52 tests in 55.491 seconds. These cover Diameter-to-Width, explicit
same-meaning carry, different keys/types/units/choices, destination values,
source and destination audit snapshots, technical search, stale previews,
duplicate rejection, permissions and move rollback. Fast verification,
13 host tests, `node --check` for both changed JS files and `git diff --check`
passed. Frappe Semgrep scanned five Python files with seven pre-existing missing
type-hint findings on unchanged specification-migration endpoint signatures and
no new findings. Initial focused run failed because MariaDB was stopped after
environment restart; the existing db and redis containers were started healthy,
and the focused and full runs then passed. No background worker was started.
After the 52-test run, the added focused
`test_stage3_meaning_key_specification_import` passed in 1.336 seconds; it
previews and applies a staged meaning-key change while preserving an existing
Item value. The full suite has not been rerun with that additional test.

Desk acceptance remains unverified: after the environment restart the browser
again returned `Browser Use could not read requirements`; the Chromium desktop
fallback again could not type because its AT-SPI provider was unavailable.
`HPI Catalog Prefix` has no import permission or `allow_import` and is seeded
by the internal `store_catalog_configuration` patch. The existing
`catalog.import_existing_catalog` imports historical Items, not prefix baseline
records. No second importer was created. At that review Stage 1's Desk and
worker retry/log gates remained open; see the final review above for the later
isolated-worker result. Stage 2 concurrency covered one interleaving; its 500-Variant
guard and single development-site timing are not a production benchmark.

## Stage 2 acceptance follow-up, 2026-12-08

Started from `de58c4d75cec56995f7bc46d8150553eb66d9d63`, clean branch
`feat/variant-spec-alignment`, on the marked site and unchanged Frappe 16.64.0
and ERPNext 16.62.0 Bench. The earlier Stage 1 Desk and worker gates were open.
Testing uncovered that the 500 limit counted Item Templates and uncoded Items.
The query now counts only coded Variants; a regression uses a reduced limit to
check that a Template is excluded.

On the disposable site `/tmp/stage2_failure.py` created two synthetic Variants,
then injected an exception on the second signature write after the first write.
Rollback restored the pre-operation snapshots of Items, specifications,
signatures, codes, allocations, counter and native Attribute value. It also
assigned a computed destination signature to a separate synthetic Item: an
Attribute value edit was rejected and rollback restored the same snapshots.
All fixtures in that experiment were rolled back.

`/tmp/stage2_concurrent.py` used two independent connections. One held the
876001 coding-type lock and saved Item 8760010002; the other attempted a native
Attribute value edit with `innodb_lock_wait_timeout=3`. The contender got
`QueryTimeoutError` 1205 after 3.35 seconds; both transactions rolled back and
the Item's code, M8 attribute/specification, signature and counter 3 remained
unchanged. This tests one ordering and timeout, not every concurrent schedule.

`/tmp/stage2_scale.py` used synthetic non-stock Items and two native Attributes
on this development Bench. Creating 500 Variants took 31.282 seconds; a native
value change over those 500 took 8.842 seconds in-process. The 501st coded
Variant caused the next edit to be rejected; rollback preserved the prior value.
The Template was excluded from the cap after the fix. The earlier implementation
rejected at 499 Variants plus one Template plus one additional Variant. All
scale fixtures were rolled back. This single development-site observation does
not establish production capacity; the cap is a conservative implementation
guard rather than a benchmark-derived threshold.

The fast verifier and `git diff --check` passed. Frappe Semgrep ran 37 rules
on the changed Python and regression files with zero findings. From the Bench,
`bench --site test_hamers_sprint1 run-tests --module hamers_item_coding.test_item_coding`
passed all 48 tests in 82.261 seconds on the final code diff. No pre-existing
background jobs were started in that run. Do not infer Stage 1 Desk acceptance.

## Stage 2 review, 2026-12-08

Starting revision was `48f76223786d8d4061c40b2ba4efa46f65dadb23` on
`feat/variant-spec-alignment`; the working tree was clean. The marked
`test_hamers_sprint1` Bench reports Frappe 16.64.0 (`d555933`), ERPNext
16.62.0 (`76df2a3`), and app 1.1.0. The two Stage 1 open items below remain.

ERPNext's `ItemAttribute.on_update` calls the native bulk update before app
hooks. The new `variant_signatures` hook recomputes affected signatures, rejects
mapped-value and duplicate conflicts, locks coding types and Items and makes
signature writes within the request transaction. A normal Item save now compares
against the stored signature, so an otherwise unchanged Item can repair a stale
signature. The diagnostic and revision-checked repair POST endpoints are in the
development guide. They block conflicts rather than changing specifications.
The implementation now caps attribute operations at 500 coded Variants; see the
acceptance follow-up for the correction to the original row count.

`bench --site test_hamers_sprint1 run-tests --module
hamers_item_coding.test_item_coding` passed all 46 tests on the disposable site.
Two new integration tests cover two Variants after a native value edit and a
stale diagnostic, revision rejection and repair; their combined focused run took
1.975 seconds including setup, which is not a performance benchmark. In a
separate synthetic console savepoint, a mapped M8 to M8X change was rejected;
rollback preserved Item 8760010002's M8 and its counter 3. Changing that value's
abbreviation left its numeric code, custom Item Name and signature unchanged;
that experiment was rolled back. The fast verifier passed. Frappe Semgrep ran
38 rules on four changed Python files and reported zero findings. Source review:
ERPNext `rename_variant_item_code` rebuilds the Item Name if a generated code
rename occurs, even after a manual name edit; its old-generated-code comparison
normally skips Hamers numeric codes. Recommend manual name review rather than
automatic overwrites. See `docs/hamers-development.md`.

At this review point, concurrency, injected failures, edit-time collision and
larger-scale evidence were pending; see the acceptance follow-up above. Real
Desk checks and background-worker retry/log behavior were unverified at that
point. See the final review above for the later isolated-worker result. No
pre-existing jobs were started.
After the full run, the stale-signature integration test was extended to cover
an otherwise unchanged normal Item save; the focused rerun passed in 1.605 seconds.
The added repair-collision regression also passed in 1.581 seconds: it reports
an existing Item holding the expected signature and refuses repair without
modifying the stale value. These two focused additions were run after the full
46-test suite; the entire suite has not been rerun with the second addition.

## Stage 1 work in progress, 2026-12-08

Branch `feat/variant-spec-alignment` has a local review commit based on
`8fd2ef94353882d88d0f7ff644d45a12bdaa2cd7`. It adds a native attribute field
to specification definitions and draft Variant value alignment. Do not deploy
or consider this stage verified. Specification migration preview reports mapped
contradictions and blocks apply; direct changes to existing mappings are guarded.
On the disposable site previewing a proposed mapping for type 989001 reported
the existing 9890010002 conflict (native M8, specification M10) without writing.
Controlled resolution uses `variant_resolution.resolve` and the coding type
Desk action: a System Manager reviews both values and a reason, the server
locks the coding type and Item, rejects stale values, saves the Item and adds
an audit comment. Preview again before applying. The import proposal retains
existing mappings when omitted and validates proposed values after conversion.
Focused console checks on the marked site: APP-02 Item 9890010002's M10/M8
conflict was reported; a stale request was rejected; explicit resolution changed
M10 to M8 and removed that conflict; rollback restored M10. An import proposal
with five conflicts blocked apply and a direct mapping edit was rejected. A
conflict-free synthetic import proposal for 879804 applied its mapping and was
rolled back. The first resolution attempt exposed a Document/dict TypeError;
it was fixed before the successful rerun. The fast verifier, `node --check
hamers_item_coding/public/js/specification_migration.js`, and `git diff --check`
passed after these edits. Full mapping acceptance tests remain to be completed.
Review absent attributes, changes after preview, native value
format compatibility and existing API clients. Site migration passed on
`test_hamers_sprint1`; `bench --site test_hamers_sprint1 run-tests --module
hamers_item_coding.test_item_coding` passed 40 existing tests. These tests do not
establish Stage 1 acceptance.
Additional disposable-site console checks used a rolled-back synthetic type
`876001` and native ERPNext `create_variant` / `create_multiple_variants`:
single M8 and multiple M10 creation populated the required mapped value;
an M8 specification on the M10 Variant was rejected, and a duplicate was
rejected with the counter remaining 3. The duplicate was rejected by the
Hamers signature check, so native duplicate detection remains unverified.
Calling the resolution endpoint as Guest raised PermissionError. These checks
used Administrator for creation and do not substitute for Desk, HTTP API or
Data Import acceptance with an authorized non-Administrator operator.
Further acceptance on 2026-12-08: the marked site's native ERPNext duplicate
validation was exercised independently using template 9890010001, the existing
M8/Flat combination, and different Hamers specs. `ItemVariantExistsError` named
9890010002; savepoint rollback left counter 989001 at 8. On a synthetic 876001
type and template 8760010001, HTTP `/api/resource/Item` as the existing
non-Administrator sprint-4 operator created 8760010002 with native and mapped
M8, rejected an M10 specification update with HTTP 417, rejected creation
with native M10 and spec M8 with HTTP 417, and created matching M10 Item
8760010003. A valid description update returned HTTP 200. Afterward counter
876001 was 3, and the rejected update left 8760010002's native and mapped
values M8. The synthetic fixtures remain on the marked site. The real Desk
test is unverified: cloud browser creation returned `Browser Use could not read
requirements`; Chromium desktop fallback could focus the address bar but text
entry failed with `AT-SPI provider ... is unavailable`. Data Import follow-up
results are recorded below. Stage 1 final acceptance remains pending.
Data Import acceptance follow-up (2026-12-08): using actual `Data Import`
documents and `get_importer().import_data()` on marked `test_hamers_sprint1`,
synthetic type 875001 had mapped Choice `size` and unmapped Text `finish`.
An insert batch preview showed two rows and no warnings: native A/spec A
created 8750010002; native B/spec A was rejected with the conflict message.
Status was Partial Success and counter/allocations rose from 1 to 2 only.
Retrying the same Data Import with corrected B/B skipped the successful row
and created 8750010003; counter became 3 and status Success. An update batch
set unmapped `finish=Blue` on 8750010002 and rejected changing the B Variant's
mapped value to A; status Partial Success and counter/allocations stayed at 3.
Retrying with B/B succeeded, preserved `finish=Blue`, and left the counter at
3. These console-driven importer runs manually observed status before console
transaction closure; because that closure did not commit the final status,
retry began from In Progress and retained the earlier failure log alongside the
successful retry. They do not prove the normal background-worker retry log
cleanup. Temporary scripts `/tmp/stage1_import_check.py`,
`/tmp/stage1_import_followup.py`, and `/tmp/stage1_import_update_retry.py`
reproduce the steps on fresh prefixes. Synthetic records remain on this site.
After this follow-up, fast verifier, 13 host unit tests, JavaScript syntax and
`git diff --check` passed. The non-browser JS check does not verify Desk. Desk
action as authorized and unauthorized non-Administrator users remains unverified
for the browser errors stated above; focused reusable automated regression tests
for the new mappings and full app-suite rerun on the final diff are described
below.

Review-commit verification, 2026-12-08: four repeatable integration tests in
`hamers_item_coding.test_item_coding` cover mapped single/multiple native
Variant creation, conflict and duplicate rejection, counter preservation,
diagnostic/apply blocking, stale/denied and explicit resolution, and native
Data Import insert/update conflict rejection. The first 44-test run failed
because its new insert CSV fixture omitted a key column; the fixture was fixed.
Run `bench --site test_hamers_sprint1 run-tests --module
hamers_item_coding.test_item_coding` from `/workspace/hamers-dev/sprint1` with
`/workspace/hamers-dev/env.sh` sourced: all 44 passed in 61.608 seconds after
the fixture correction. The fast verifier, 13 host tests,
`node --check hamers_item_coding/public/js/specification_migration.js` and
`git diff --check` passed. Frappe Semgrep rules scanned seven Python files and
reported 10 pre-existing missing type-hint findings in the unchanged whitelisted
signatures of `specification_import.py` and `specification_migration.py`; no
findings were reported on the new resolution endpoint.

Worker retry remains unverified: `get_workers()` returned `[]` and `get_queues()`
reported two default and seven long queued jobs on this shared Bench. No worker
was started because it would also execute those pre-existing jobs. The console
retry above is not evidence of normal background-worker log cleanup. Real Desk
testing with authorized and unauthorized non-Administrator users remains blocked
by the recorded browser errors. Stage 1 final acceptance remains pending.
`PATH=/workspace/hamers-dev/stage1-tools/bin:$PATH ./scripts/verify.sh fast`
passed; this is static verification only. The disposable Bench reports Frappe
16.64.0, ERPNext 16.62.0 and Hamers 1.1.0 at the base commit.

Last Updated: 2026-12-07

## Current Objective

Sprint 4 end-to-end acceptance is complete on top of Sprint 1 (`a3f8a2a`), Sprint 2 (`e6c3c98`), and Sprint 3 (`6260b9b`). No further feature objective has been selected. See the [Sprint 4 acceptance record](docs/hamers-sprint4-acceptance.md) for the result matrix, operator procedure, and limits.

## Sprint 4 acceptance, 2026-12-07

The current newest compatible stable-v16 pair remains Frappe `v16.63.1` (`042b58972f7c9292cbf629e4fbac336d29391195`) and ERPNext `v16.62.0` (`76df2a3f07707d8741862b28f2dfa18078763580`). Official release listings independently checked on 2026-12-07 show publication dates of 2026-12-04 and 2026-12-02. ERPNext requires Frappe `>=16.60.0,<17.0.0`; Hamers requires both apps `>=16.61.0,<17.0.0`. Actual Bench: Python 3.14.10, Bench CLI 5.31.1, Frappe 16.63.1, ERPNext 16.62.0, app 1.1.0. The pair did not change, so earlier acceptance suites did not need a pair-change revalidation.

The marked disposable MariaDB site `/workspace/hamers-dev/sprint1/sites/test_hamers_sprint1` passed read-only smoke, migration, and all 40 tests in `hamers_item_coding.test_item_coding`. A regression test added in Sprint 4 covers pre-allocation rejection for Purchase Order Item, Sales Order Item, BOM Item, Work Order, and Stock Ledger Entry references. Existing tests cover Pricing Rule Detail, zero-quantity Bin, and stock/serial/batch/asset flags. The host harness has 13 passing tests; `./init.sh`, fast verification at 100/100, JavaScript syntax, diff checks, and Semgrep on the changed test file passed.

On Desk, a System Manager/Item Manager corrected the family and leaf titles and moved the same Item from `9980010001` to `9980020001`. The move preview showed destination prefix, retained Size value `5`, and its Comment dependency without allocating. After confirmation, the Item retained its values, the Comment Link resolved to the new code, and the old allocation remained `Issued`. Both title audits and the move audit record the responsible user and reason. Source counter remained 1; destination counter is 1 after its first successful issue.

The confirmation took 2,916 ms from the browser's **Move Item** click to the successful response for one Item with one Comment. At end of this acceptance run, the site contained 31 Items and 67 Comments and Frappe exposed 117 Item Link fields; those counts include other Sprint 3 and concurrency fixtures. This is a single development-site observation, not a production-scale or repeated percentile benchmark.

The independent concurrency check passed again: one ordinary issue and two identical move confirmations on one destination prefix produced two distinct codes exactly once; a late Comment write and an existing Item Price blocked the corresponding move. Purchase/sales documents, BOM/production records, and stock-ledger references are unsupported and were tested as unsubmitted/direct Link fixtures that rejected before allocation. No posted purchase/sales transaction or valued stock history was created, and no production quantity/value was changed. The operator must review external text/labels and pause integrations that write old codes. Production upgrade/deployment was outside this sprint.

## Verified release pair

Checked the official release listings independently on 2026-12-07. The same pair remains the newest compatible set of published stable v16 tags. ERPNext requires Frappe `>=16.60.0,<17.0.0`. Hamers requires both apps at `>=16.61.0,<17.0.0`. The Bench uses Python 3.14.10 and Bench CLI 5.31.1. [Frappe releases](https://github.com/frappe/frappe/releases), [ERPNext releases](https://github.com/frappe/erpnext/releases), [Frappe metadata](https://github.com/frappe/frappe/blob/v16.63.1/pyproject.toml), [ERPNext metadata](https://github.com/frappe/erpnext/blob/v16.62.0/pyproject.toml), [Hamers metadata](pyproject.toml)

| Component | Exact tag | Commit |
| --- | --- | --- |
| Frappe | `v16.63.1` | `042b58972f7c9292cbf629e4fbac336d29391195` |
| ERPNext | `v16.62.0` | `76df2a3f07707d8741862b28f2dfa18078763580` |

Native rename updates the Item identity and Link values. ERPNext's Item hook updates `item_code`; the move runs a normal Document save for the new group and specifications. ERPNext preserves existing Item default rows and can copy group defaults to an Item with none. Frappe commits a successful POST and rolls back an exceptional POST. [Item guide](https://docs.frappe.io/erpnext/item), [Renaming Documents](https://docs.frappe.io/erpnext/renaming-documents), [Document API](https://docs.frappe.io/framework/user/en/api/document), [database transaction model](https://docs.frappe.io/framework/user/en/api/database#database-transaction-model), [native rename](https://github.com/frappe/frappe/blob/v16.63.1/frappe/model/rename_doc.py), [ERPNext Item controller](https://github.com/frappe/erpnext/blob/v16.62.0/erpnext/stock/doctype/item/item.py)

## Verification evidence

Initialization and the fast verifier scored 100/100. All 13 host tests, JavaScript syntax, and the diff check passed. Run from the repository root.

```bash
./init.sh
./scripts/verify.sh fast
python3 -B -m unittest discover -s tests -v
node --check hamers_item_coding/public/js/item.js
git diff --check
```

The Bench is `/workspace/hamers-dev/sprint1` and the marked disposable MariaDB site is `test_hamers_sprint1`. Set `app_repo` to the linked checkout before running these commands from Bench.

```bash
bench version
bench_root="$PWD"
(cd sites && "$bench_root/env/bin/python" "$app_repo/scripts/harness/site_smoke.py" \
  test_hamers_sprint1 hamers_item_coding 16.63.1 16.62.0)
bench --site test_hamers_sprint1 migrate
bench --site test_hamers_sprint1 run-tests --module hamers_item_coding.test_item_coding
```

The read-only smoke check, migration, and all 39 Bench tests passed on the pinned pair. Tests cover same- and cross-family moves, permissions, stale and repeated requests, technical duplicates, exhausted capacity, and rollback after allocation, native rename, and issuance. The Hamers asset build passed with `bench build --app hamers_item_coding --force`.

A headless Chromium run used System Manager and Item Manager on the marked site. The preview showed the destination family, prefix, and mapped specification without publishing a code. The POST opened the same Item at `0940020001`, and the audit preserved `0940010001`. The standalone server did not include realtime browser delivery.

The independent database-connection test ran from the Bench `sites` directory.

```bash
"$bench_root/env/bin/python" /workspace/scratch/hamers-sprint3/verify_parallel_moves.py
```

An ordinary issue and two matching confirmations ran concurrently. They produced two distinct codes, and one confirmation replayed the existing result. A Comment writer racing after the move could not use the old code. An Item Price that committed first blocked the move.

The [Frappe Semgrep rules](https://github.com/frappe/semgrep-rules/tree/81a6e3d47a328249e8ddf04c586e493dd5553002) found one pre-existing style finding on the host verifier's map call. They reported no new findings.

## Blockers and scope limits

The dependency scan checks installed Link and Dynamic Link metadata and the ERPNext Pricing Rule's text Item Code. It rejects operational references and tracks approved administrative links through native rename. It does not inspect arbitrary text, virtual references, external databases, or direct SQL writers. The operator reviews and pauses those integrations. Normal Document saves, submits, updates after submit, and cancels lock referenced managed Item codes so they cannot add a late link to the old code.

A move locks the two coding types in prefix order, then the source Item and destination counter. The database can roll back a lock timeout or deadlock. Reload and preview again if the source still has its old code. If confirmation already committed, retry with the same request and values.

## Files for the next session

- [Item move](hamers_item_coding/item_move.py) has the expiring preview, native rename, destination validation, and issuance.
- [Dependency check](hamers_item_coding/move_dependencies.py) has the installed-schema scan, supported references, and ordinary writer locks.
- [Sprint 1 baseline](docs/hamers-sprint1-baseline.md) records the earlier design and both predecessor acceptance gates.

## Next Session

Sprint 4 is the stop point for this delivery. Follow [AGENTS.md](AGENTS.md), inspect Git state, and use the acceptance record before starting any separately scoped work.
# Eiva CFO first-install demo preparation

The requested first-install demo is scoped to the existing `hamers_item_coding`
Frappe app, displayed as **Eiva Persian Frappe**. Three native Desk reports and
the CFO settings/mapping DocTypes are present in the release branch. The report
switch defaults off. Installation does not populate approved mappings or
activate reports.

The current build is suitable for a guided demonstration after an administrator
reviews account mappings and enables reporting. It is not a completed D05/D06
acceptance release. Inclusive global voucher-number mapping across source
DocTypes is not implemented; source-series ranges remain available. No company
IRR records or additional D06 tests were used, at the user's direction.

Verification for this preparation:

- `PATH=/workspace/.hamers-cloud/host/bin:$PATH ./init.sh` — pass.
- `PATH=/workspace/.hamers-cloud/host/bin:$PATH ./scripts/verify.sh fast` — pass; Harness 100/100.
- `PATH=/workspace/.hamers-cloud/host/bin:$PATH python3 -B -m unittest discover -s tests -v` — 13 tests passed.
- `git diff --check` — pass.

The production-site/IRR acceptance matrix, report screenshots and workbook
samples remain outside this first-install demo preparation. Keep the finance
feature enabled only after a reviewer confirms mappings and permissions for the
demonstration company. Continue D05/D06 from `feature_list.json` before any
financial production sign-off.
# CFO native alignment: unfinished work

The `codex/cfo-native-alignment` branch contains preliminary changes for voucher
category and subtype selection, source-document subtype resolution and analytical
balance labels. These changes have not been deployed. Do not treat them as ready
for installation until Desk, security and financial acceptance have been completed.

On the marked isolated worker, the existing synthetic scenario reported assets
200, equity 160, provisional profit 40 and a difference of 0; a filtered cash
scenario showed a 200 analytical difference. Fourteen finance unit tests and the
fast Harness checks passed. Source-access denial and invalid subtype have unit
coverage. This is not a full native reconciliation across fiscal years.

Next: verify the dependent controls in Desk; test historical/mismatched GL
subtypes and permission restrictions against real source documents, all supported
source types and hooks; reconcile opening, prior-year unclosed profit and period
closing cases directly with native ERPNext; review existing settings compatibility,
company isolation and performance. Do not deploy without completing these checks.
# Trial Balance format selector — Sprint 2

The existing Eiva Semantic Trial Balance accepts `trial_balance_format` values
`two`, `four`, and `six`; omission defaults to `six`. This controls returned
columns after the normal calculation. Existing monetary row values are unchanged.
Unit tests cover column sets, default, net group balances and gross turnover.
The marked disposable worker exercised all formats with the same closing values
and existing synthetic filters. The fast Harness passed. Real Desk interaction,
same-page refresh, RTL and export were not tested in this sprint. Grouped headers
and grouped Excel headers are reserved for Sprint 3. Prior voucher-category work
on this branch remains unfinished as documented below; do not deploy as complete.
# Trial Balance grouped headers — Sprint 3

The report-specific DataTable adapter adds a parent row using measured header
cell bounds, labels each monetary pair, and reapplies it after header rebuilds.
Column reordering is disabled for this report; sorting and resizing remain.
The installed DataTable package (1.22.0) was exercised in a standalone
Chromium/Playwright fixture in English and Persian for two, four and six
monetary columns, repeated switches, sort and resize. Three headers per six
column layout and one header per two column layout were observed, with one
parent row only. Screenshots are in `/workspace/results/trial-balance-headers/`.
This fixture is not the ERPNext Desk page: the site listener on port 3000 was
unavailable. Horizontal scrolling, real Desk lifecycle, screen readers and the
Excel download need independent verification. Standard Excel continues to use
Frappe's single-row labels; its export pipeline has no grouped-header hook.
The prior voucher filter work on this branch remains unfinished. Do not deploy
until those issues and live acceptance are addressed.
# Trial Balance Sprint 4 — partial acceptance

Executed `/workspace/scratch/eiva-sprint4.py` with PYTHONPATH pointing to this
worktree, on the marked disposable worker database at port 13317. Synthetic
entries and setting edits were rolled back. Four posting accounts reconciled to
native ERPNext Trial Balance for 2026-01-01 and 2026-04-01 starts, at precision
0.01; for each the opening plus period equation equaled closing. For the April
start cash was 100/0, 70/30, 140/0; equity 0/100, 30/70, 0/140; an expense
changed 10/0, 0/20, 0/10. Each pair is debit/credit. Three format outputs
returned identical underlying row values and the selected column sets. A
cancelled 11 journal was excluded. Three Excel files were generated and opened
with openpyxl; all had zero merged ranges. A filtered cash report returned
100/0, 70/30, 140/0 and the analytical subset warning. Tests covered no
custom Finance Book, no opening-flag voucher or period-closing voucher.

The Frappe DataTable standalone RTL/LTR fixture from Sprint 3 is not a live
Desk acceptance. Excel grouping, live report switching, actual fiscal year-end
and multiple Finance Books need acceptance before production use. The branch
also contains unfinished voucher subtype/category changes. Do not deploy as a
fully accepted release. Follow docs/release.md for backup and in-place upgrade
after approval; restore matching database and files plus prior app revision if
rollback is required.
# Financial report filter UX

Deployment follow-up: the existing main Cloud site at DB port 13306 was
upgraded to code `5906f67`; asset build and site migration completed. A
missing local `node_modules/@framework/ui` link initially broke Frappe's
page-island build; restoring the local dependency link made the subsequent
build succeed. Standard Bench backup failed because the host dump executable
was unavailable. A verified MariaDB container dump and public/private files
archive were saved at `/workspace/scratch/ux-site-backup/`. Before/after
fingerprints of Company, Account, GL Entry, Item, Item Group and HPI Code
Allocation matched. Frappe 16.65.0 and ERPNext 16.62.0 remained installed.
All three reports rendered using QA-T01 and fiscal year 2026 on the actual
site at desktop and mobile widths; the tested account was English. Persian
Desk testing used the isolated worker. The main site's finance feature was
already enabled and user language was not modified. The only configured
company for Fiscal Year 2026 on the main site is QA-T01. Temporary development
web servers were stopped after testing; normal service management is separate.

The report controls now group existing filters, retain values when collapsed,
show changed-filter counts, retain visible labels, and use Persian RTL. Report
and settings page titles omit Eiva while internal names and routes stay intact.
On the marked worker at DB port 13317, migration succeeded and 57 Item Coding
tests passed. The three reports were opened in Frappe Desk through a temporary
local web server with local assets served by the browser test; desktop and mobile
widths and Persian/English titles and controls were checked. See screenshots
`/workspace/results/filters-fa-1280-0.png` and `filters-fa-390-0.png`. The
standalone fixture verified counts and value preservation. Synthetic report
reconciliation and Excel generation passed. Print, all saved-filter paths,
all financial edge cases and custom subtype hooks remain unverified. The branch
contains earlier unfinished voucher filter and grouped-header work, so passing
these checks does not constitute full financial production acceptance.

## Native report filter controls

The three CFO reports now use native collapsible filters and a separate checkbox area. The clear action restores advanced defaults while retaining primary filters. The report-specific collapse adjustment computes the visible row from actual positions in RTL and after resizing. Fast verification passed using Ruff 0.15.6; 15 financial tests and 13 harness tests passed. Persian browser checks on the marked disposable worker covered all reports at 1400px and 390px, and a resize from desktop to mobile. Synthetic combined voucher, category, date, account, cost center and ledger filters passed. Excel export was inspected for Persian labels and numeric cells. Frappe print HTML and Chromium PDFs rendered for all reports; Frappe's own PDF endpoint returned 500 due to missing wkhtmltopdf. No physical printing or production-site verification was performed. Temporary worker settings and language were restored.

## Account-level proposal dialog

A read-only permission-checked endpoint proposes the four CFO-approved HamersPlasma account rules with matching titles and parent numbers. Settings presents company-scoped editable proposals; selected nonblank rows are appended to the unsaved form, with duplicates skipped. The normal settings save and permissions govern persistence. Read-only Desk verification on the Cloud site returned 179 accounts and the four expected suggestions, and selected one row in the unsaved form without saving. Focused permission and rule unit tests and fast checks passed. Save/reload on the disposable site and skipping a previously saved mapping passed; the temporary mapping was removed. Persian UI and other company trees still need further verification. No other financial classification was inferred and Asset floating detail remains separate unfinished work.

## Proposal repeat and MultiSelectList fix

Repeated proposal retrieval excludes existing saved and unsaved rows; worker tests verified save/reload, edits, deletion and duplicate validation. A simulated A/B/A response race and failed request verified that stale rows are cleared and older responses ignored. The Account Ledgers MultiSelectList supplies the description field required by installed Frappe and initializes options before displaying the selected default, removing literal undefined and raw default labels. The actual Persian session showed «حساب کل». Fast checks and 17 finance tests passed. Worker test state was restored. Asset floating detail remains separate unimplemented scope.

## S02 native Balance Sheet experiment

The parser and non-whitelisted worker entry point are in `hamers_item_coding/eiva_cfo_reporting/s02_native_profit.py`. It supports only the marked disposable S00 company and exact Frappe 16.65.0 / ERPNext 16.62.0. It rejects other filters and multiple fiscal years. It is not connected to the public report. Root totals must exist, so native reports that omit a zero root are rejected. Equity is aggregate; retained earnings is not extracted separately.

Worker port 13317 tests in English and Persian: 2026 closed current profit 0, equity 26075, assets and total 51075; 2026 unclosed current profit 75, equity 26000, total 51075; 2027 unclosed prior 75, current 0, equity 26200, total 51275; 2027 closed current loss -200, prior 0, equity 26275, total 51075. Unclosed loss was -200 with prior 75 and equity 26200. Temporary vouchers and closing cancellation were rolled back. The native accumulated 2026–2027 report gave 75 and -125, not individual-year 75 and -200. Cross-year execution is rejected until a supported native per-year design exists.

The native template proof showed omitted accounts, double counting from overlapping selectors, and contra-account discrepancies. No coverage enforcement was added. Native segment currency metadata needs an app-level adapter; an IRR/EUR metadata experiment preserved raw amounts. The native PDF endpoint still needs wkhtmltopdf. Template print labels and comparative print output need further work. No production data, core code, or approved mapping changed. Tests used Administrator; representative non-admin users remain untested.

## S03 independent annual comparison

`eiva_cfo_reporting/s03_fiscal_comparison.py` calls the isolated S02 entry point separately for each complete, consecutive, company-applicable fiscal year. It rejects unsupported options, duplicate, disabled, missing, overlapping, and nonconsecutive years. Each result includes actual Fiscal Year start and end dates, company currency, native totals, current profit, prior profit, and a retained-earnings identification status. It is not whitelisted or linked to public reports.

The opt-in test `test_s03_integration.py` runs on the marked S00 worker at port 13317. It enables the report inside a savepoint, tests English and Persian twice per scenario, compares each result to an independent native run, and restores the savepoint. Closed 2026 and 2027 each had profit 0, prior 0, equity 26075/26275, assets 51075/51275, and liabilities 25000. With the 2026 closing cancelled and a temporary 2027 expense, 2026 had profit 75, prior 0, equity 26000, assets 51075, liabilities 25000; 2027 had profit -200, prior 75, equity 26200, assets 51075, liabilities 25000. Total was 51075 each year. Two newly created finance books with default entries included matched the baseline. A temporary expense of 10 in book A changed its 2027 profit to -210 while book B stayed at -200. Repeated results matched, row counts were restored, and the closing voucher returned to submitted status.

The 2025–2027 test stops on 2025 because its native standalone result omits the zero liability total required by S02. No zero is fabricated. A Period Closing Voucher names its closing account, and the two S00 vouchers point to `Retained Earnings - S00`; this does not prove a unique approved retained-earnings classification. The native 2027 row for that account showed 75 in opening and ending balance. Company has no dedicated retained-earnings setting in this version. Results therefore keep total equity and report retained earnings as not separately identified. A future mapping needs finance approval and a validated method that does not count it twice.

Still open: safe handling of omitted native root totals and three-year comparison; fiscal-year tests with real disabled, mismatched and overlapping records; further finance-book edge cases; non-admin permission execution; retained-earnings identification; account coverage and contra accounts; segmented currency metadata; native print/PDF and wkhtmltopdf; public-report integration. Do not mark S02 or S03 production-ready.

## S03: verified omitted liability

The 2025 missing Liability total is handled by the isolated read-only fallback in `s03_zero_liability.py`. It checks original native sections against same-scope native section calculations, tests displayed and unrounded Liability values, and only then passes a verified zero total to the existing parser. The S00 2025–2027 fixture now passes in English and Persian, including separate native runs, a selected finance book, an actual zero-net debit/credit pair and a nonzero liability. The no-account case is mocked. See `docs/s03-native-liability-validation.md`. Asset or Equity omission, broader permission cases, retained-earnings mapping and public integration remain unsupported.

## S04 account coverage prototype

`eiva_cfo_reporting/s04_account_coverage.py` is a non-whitelisted worker-only validator for two named synthetic companies. It checks permissions and reports source Account Data selections per Asset/Liability/Equity posting account, including native Balance Sheet amounts and separate semantic-level diagnostics. Native View Account Coverage unions distinct accounts and does not report row multiplicity. The real S00 PoC selected 5 of 37 posting accounts and left 32 uncovered, including an account with 75 IRR. Coverage does not establish that calculated totals or business classifications are correct. Opt-in integration tests, 12 S02/S03 tests and 17 financial regressions passed. See `docs/s04-account-coverage.md` for evidence, commands and remaining work. No real company data or approved mappings were changed.

## S05 formula inclusion prototype

`eiva_cfo_reporting/s05_formula_coverage.py` traces signed Account Data paths through additive native formulas. It requires caller-supplied target references, checks S04 scope, native source values, native formula evaluation and the S02/S03 native total before verifying an account. It does not approve the chosen target or certify the entire statement. P&L/Custom API paths, non-linear formulas, ambiguous references, insufficient precision and mismatched totals remain not verified. Worker tests cover independent 2025–2027 comparisons, nested/repeated/cancelled paths, contra and unclosed profit. Read `docs/s05-formula-inclusion.md` for exact cases and remaining work. No public integration, production changes or retained-earnings mapping were made.

The native 2027 PoC engine returned GTA 51,275, GTL 51,275 and PROFIT 75, while the independent native Balance Sheet returned current profit 0 and unclosed prior profit 0. Treat the credit-side formula as unverified. S05 now uses the installed native period list and dependency order and rejects disabled templates or hidden final targets. An actual enabled non-admin system user lacking GL access was denied without account disclosure; a representative row-restricted financial user remains untested.

## S06 native two-sided profit bridge

`eiva_cfo_reporting/s06_two_sided.py` is a non-whitelisted, disposable S00-only prototype. It runs S03 per fiscal year, preserves S02 row-identity status, calls S04/S05, injects native current and unclosed profit into contract-checked native template placeholders, and uses the native DataFormatter. It refuses to certify coverage, profit paths or totals when evidence is ambiguous. `overall_readiness` is scoped to synthetic numeric/segment checks; production, visual RTL, currency formatting, print/PDF and Excel are not verified. The test template and transactions are created under a savepoint and rolled back. S05 now evaluates supported zero-valued dependencies and both S05/S06 surface native rounding errors rather than turning them into zero. Exact scenarios, commands and numeric values are in `docs/s06-two-sided-prototype.md`.

The S06 bridge hard-checks the marked worker site and port, checks template snapshots and source balances again before rendering, and returns no numeric presentation when those checks fail. It retains native `rounded` behavior while surfacing formula and rounding exceptions. S02/S03 now carry native profit-row identity status. See the S06 evidence document for the full matrix.

## S07 partial handoff

`s07_currency_metadata.py` corrects segmented Currency column `options` in the isolated S06 result. It is not a UI and does not establish actual IRR/EUR screen formatting. S07 still needs the isolated preview route, an authorized synthetic template and review UI, status presentation, comparative layout, permission tests, browser screenshots, independent Excel/print/PDF checks, and release planning. Do not deploy or call this complete. See S06 restrictions in `docs/s06-two-sided-prototype.md`.

## S07 isolated preview handoff

The guarded `/s07-preview` website page calls `s07_preview.preview` and S06 only on the marked worker at `hamers.localhost`, port 13317. Its separate template is `S07 UNAPPROVED Preview`. The S00 worker setting `Eiva CFO Reporting Settings.enabled` was changed from 0 to 1 so the existing report-enabled guard passes. No permission or accounting records were changed for setup. Local browser screenshots are in `/workspace/s07-evidence/`. This is a Bootstrap website preview, not a native query report and not production ready. See `docs/s07-isolated-preview.md` for test scope, server command, financial values, and open checks.

## S07 output and access follow-up

`s07_output.py` builds XLSX using Frappe from independently rerun S06 data. `/s07-print-preview` uses the same protected scope and checks GL Entry print permission. The browser print PDF is not the configured Frappe PDF path. The latter stalled for 120 seconds in CDP DOM.enable; the server PDF button is disabled. The permitted non-admin test required both Accounts Manager and System Manager. A temporary Account user permission was rejected and both synthetic records were rolled back. The -200/75 browser screenshot replays a response from an actual rollback-only calculation; it is not an end-to-end browser scenario. Actual EUR is outside the S00-only guards. See `docs/s07-isolated-preview.md`.

## S08 finance preview access

S06 invokes S05/S04 with semantic mapping disabled. S04 uses permission-checked Account records for company ancestry in that mode, while native coverage and formula checks remain active. `require_reporting` still checks the enabled flag, report and full ledger. The preview and output show semantic mapping as NOT EVALUATED. S04/S05 callers retain their old default behavior. Browser tests used and removed four temporary users without System Manager. The server PDF remains disabled. See `docs/s08-finance-preview-access.md`.

## S09 isolated report integration

The existing query-report route exposes `balance_sheet_view=two_sided` only through S09's strict S00 disposable guard. `s09_balance_sheet.py` builds native report-grid rows from S06 results, exposes status rows, and rejects unsupported filters. Existing semantic view remains the default. The report JavaScript clears and restores legacy filters while switching modes. Native XLSX cells are numeric after a guarded Decimal conversion. The numeric conversion rejects values beyond 15 significant digits or values that do not round-trip. Current/non-current and semantic-level mapping are NOT EVALUATED in the two-sided mode. Server PDF remains blocked by missing wkhtmltopdf. See `docs/s09-integrated-balance-sheet.md`.

## Stabilization 1 handoff

The app source remained unchanged after S09 commit `9d02eb5`. New review evidence and install notes are in `docs/stabilization-1-existing-reports.md` and `docs/evidence/stabilization-1/`. On the disposable worker, a finance user without System Manager opened all three reports. Unauthorized, account-restricted, and other-company requests were denied. Native and Eiva Trial Balance totals matched for S00 Synthetic IRR, 2026. Native GL comparison matches after excluding the Period Closing Voucher because Eiva's default omits it. Trial Balance two/four/six headings were switched repeatedly in Persian. Excel numeric cells and native print preview passed. Server PDF is blocked by missing `wkhtmltopdf`. `./scripts/verify.sh fast` could not run Ruff. The combined finance test command was interrupted and has no final summary. This is not production acceptance. The preview remains guarded to the disposable S00 test company.

## Upgrade from main

Use `codex/eiva-cfo-main-upgrade` for reviews of upgrades from `main`. Both the prior demo and `main` are ancestors. The app ID, hooks and patch list are unchanged. The initial Item Coding test run caught a blank row already present in the Persian CSV on `main`. After its removal, all 57 tests passed. The combined disposable finance run passed 60 tests. Use the [upgrade handoff](docs/eiva-main-upgrade.md) for the test scope and install steps. Real-company acceptance and the server PDF dependency remain open.

## Company two-sided Balance Sheet

Migrate the new profile DocType before opening the configured company view. A System Manager reviews the template and explicit references. The report requires the selected company's full ledger and template access. The disposable tests verified numeric reconciliation, fail-closed configuration and native PDF in English and Persian. See docs/eiva-company-balance-sheet.md for profile setup, filter limits and the Cloud dependency. HamersPlasma did not exist in the disposable site.

## Configured Balance Sheet closing baseline

Run test_company_closing_baseline_against_native on the marked disposable worker with EIVA_COMPANY_TEST=1. It checks the configured company view directly against native ERPNext with the same fiscal years and finance-book scope. It uses the existing 2026 synthetic closing voucher and a temporary 2027 loss, then rolls them back. Keep these amounts as the baseline for the retained earnings row. Real-company D06 acceptance remains open.

## Retained earnings disclosure

Migrate the profile's new Reviewed Retained Earnings Accounts table. An empty mapping produces a blank, explicitly unidentified disclosure. A reviewed list produces a signed subtotal inside equity. The synthetic closing tests compare each account with raw native ERPNext and check that equity and grand totals do not change from showing the row. No mapping has been approved for HamersPlasma. See docs/eiva-company-balance-sheet.md.
