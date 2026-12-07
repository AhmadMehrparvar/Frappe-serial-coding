# Sprint 4 end-to-end acceptance

Checked 2026-12-07 on the marked disposable site `test_hamers_sprint1` in `/workspace/hamers-dev/sprint1`.
The repository commit under test was `6260b9b`; the Sprint 4 regression test was added in this run.

## Stable release pair

The official release listings were checked independently on 2026-12-07. Frappe `v16.63.1` (published 2026-12-04) and ERPNext `v16.62.0` (published 2026-12-02) remain the newest published stable tags in major version 16. Neither release is marked as a draft or prerelease. No unreleased branch was used.

| Component | Tag | Commit |
| --- | --- | --- |
| Frappe | `v16.63.1` | `042b58972f7c9292cbf629e4fbac336d29391195` |
| ERPNext | `v16.62.0` | `76df2a3f07707d8741862b28f2dfa18078763580` |

ERPNext's tagged `pyproject.toml` requires Frappe `>=16.60.0,<17.0.0`. Hamers requires both Frappe and ERPNext `>=16.61.0,<17.0.0`; the selected pair satisfies all three ranges. Actual Bench versions were Frappe 16.63.1, ERPNext 16.62.0, Hamers Item Coding 1.1.0, Bench CLI 5.31.1, and Python 3.14.10.

Sources: [Frappe releases](https://github.com/frappe/frappe/releases), [ERPNext releases](https://github.com/frappe/erpnext/releases), [Frappe v16.63.1 release](https://github.com/frappe/frappe/releases/tag/v16.63.1), [ERPNext v16.62.0 release](https://github.com/frappe/erpnext/releases/tag/v16.62.0), [Frappe dependency metadata](https://github.com/frappe/frappe/blob/v16.63.1/pyproject.toml), [ERPNext dependency metadata](https://github.com/frappe/erpnext/blob/v16.62.0/pyproject.toml), and [Hamers dependency metadata](../pyproject.toml).

## Acceptance results

| Area | Result | Evidence and limits |
| --- | --- | --- |
| Family and leaf title correction | PASS | In Desk, a System Manager/Item Manager corrected both titles; the resulting family and leaf forms displayed the corrected names. The saved Item still had code `9980010001`; the approved numeric mappings and tree were retained. Both `HPI Group Title Correction` rows record actor, reason, and old/new titles. Source counter remained 1. |
| Item move | PASS | The same saved Item moved within its corrected family from `9980010001` to destination code `9980020001`. Preview showed destination family, prefix, the retained Size value `5`, and a Comment dependency without exposing or allocating the final code. Confirmation updated the Item Group, coding type, Item Code, and native Comment reference. |
| Destination defaults and specifications | PASS | The operator expanded **Review defaults and taxes** in Desk. The fixture had no Item Group defaults or taxes configured (each section displayed **None**); the required Size specification was retained. The saved Item still has Size `5`. |
| Traceability and counters | PASS | The original `HPI Code Allocation` remains `Issued` with original group snapshot `998001 | S4 Source original`. `HPI Item Move` records old code, new code, source/destination group snapshots, actor, reason, and the same Item. Destination counter is 1 after the move; preview did not allocate. |
| Supported linked records | PASS | The moved Item's Comment now references `9980020001`. The preview listed Comment for operator review. Earlier move audit links, Files, and Comments are the supported administrative links. |
| Purchase, sales, manufacturing, and stock dependencies | PASS: BLOCKED BEFORE ALLOCATION | The app test suite and a disposable-site probe verified that Purchase Order Item, Sales Order Item, BOM Item, Work Order, Stock Ledger Entry, Pricing Rule Detail, and even a zero-quantity Bin block the move without advancing the destination counter. The added regression creates unsubmitted Link fixtures directly; no posted purchase/sales transaction or valued stock ledger was created. Items with these operational dependencies remain unsupported. No posted quantities or values were changed. |
| Ordinary creation, historical imports, and specification updates | PASS | The 40-test app suite covers normal issue and update, reserved/historical code rules and staged imports, and specification preview/apply and synchronization. |
| Permissions, failures, retries, and concurrency | PASS | The app suite rechecks denied roles, stale previews, duplicate/repeated requests, destination capacity, and rollback after allocation, rename, and audit failure. The independent concurrency check ran ordinary issuance with two matching move confirmations on one destination prefix; exactly two distinct codes were issued. Late Comment insertion and a previously committed Item Price each blocked a move. |
| Desk confirmation duration | PASS, LIMITED OBSERVATION | A headless Chromium Desk run measured 2,916 ms from clicking **Move Item** through the successful confirmation response for one Item with one Comment dependency. It ran on this disposable development Bench, with 117 installed Item Link fields scanned. At the end of the verification run the site held 31 Items and 67 Comments; the row counts include unrelated acceptance/concurrency fixtures. This single browser observation is not a production latency benchmark. |
| External references and labels | MANUAL OPERATOR GATE | Frappe's native rename updates declared Links and Dynamic Links, not arbitrary text, printed labels, external systems, or custom scripts. Review these references and pause integrations that write the old code before confirming a move. |

## Operator procedure

Use a System Manager with write access to the Item Group for title corrections. Open the family or leaf in Desk, choose **Correct Title**, enter the new title text and a reason, then verify the corrected group and audit record. The action preserves the numeric identity and current Item Codes.

For a move, use a System Manager with Item write permission and read permission for both catalog assignments. Open the saved Item and choose **Move to Item Group**. Select the approved destination leaf, preview the family, prefix, specifications, defaults, and dependencies, review any defaults/specification changes, and inspect external references. Enter a reason and confirm. The UI opens the same Item under its new code. Look up the old-to-new record in **HPI Item Move** by `old_code`; the old allocation remains in **HPI Code Allocation**. Repeating the same confirmation returns its recorded result.

Do not move an Item that has purchase/sales documents, production/BOM links, stock or valuation history, serial/batch tracking, asset tracking, supplier/customer mappings, or variants. The move is deliberately limited to standalone non-stock Items. A zero balance does not establish that stock history is absent.

## Commands and verification

Run from the repository root, after loading the Bench tool environment into `PATH`:

```bash
./init.sh
./scripts/verify.sh fast
python3 -B -m unittest discover -s tests -v
node --check hamers_item_coding/public/js/item_group.js
node --check hamers_item_coding/public/js/item.js
git diff --check
```

Run on the marked disposable site, from `/workspace/hamers-dev/sprint1`:

```bash
bench version
bench_root="$PWD"
app_repo=/workspace/Frappe-serial-coding
(cd sites && "$bench_root/env/bin/python" "$app_repo/scripts/harness/site_smoke.py" \
  test_hamers_sprint1 hamers_item_coding 16.63.1 16.62.0)
bench --site test_hamers_sprint1 migrate
bench --site test_hamers_sprint1 run-tests --module hamers_item_coding.test_item_coding
```

The read-only smoke check passed with expected Frappe 16.63.1 and ERPNext 16.62.0. The Desk test used the selected role and this matching site. The independent concurrency script from the Sprint 3 acceptance workspace passed again; it is not part of normal CI. The Frappe Semgrep rules at commit `81a6e3d47a328249e8ddf04c586e493dd5553002` reported zero findings on the changed test file after using `frappe.db.get_single_value` for the Single DocType value.

GitHub Actions runs fast verification and host tests. Bench migration, the MariaDB app suite, Desk, and the independent concurrency check remain manual acceptance gates. No production upgrade or deployment was performed.
