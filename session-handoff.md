# Session handoff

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
