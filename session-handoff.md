# Session handoff

Last Updated: 2026-12-07

## Current Objective

Sprint 2 adds controlled title correction for approved Item Group families and leaves. The work starts from Sprint 1 commit `a3f8a2a`. Native Item Group Links, the approved catalog baseline, and the correction audit stay consistent in one POST transaction. Issued Item Codes and Series counters keep their values.

## Verified release pair

The independent official listings still select the pair below. Frappe and the app require Python 3.14. ERPNext requires Frappe `>=16.60.0,<17.0.0`. Hamers requires both apps at `>=16.61.0,<17.0.0`. [Frappe releases](https://github.com/frappe/frappe/releases), [ERPNext releases](https://github.com/frappe/erpnext/releases), [Frappe package metadata](https://github.com/frappe/frappe/blob/v16.63.1/pyproject.toml), [ERPNext package metadata](https://github.com/frappe/erpnext/blob/v16.62.0/pyproject.toml), [Hamers package metadata](pyproject.toml)

| Component | Actual version | Tagged source commit |
| --- | --- | --- |
| Frappe | `v16.63.1` | `042b58972f7c9292cbf629e4fbac336d29391195` |
| ERPNext | `v16.62.0` | `76df2a3f07707d8741862b28f2dfa18078763580` |
| Hamers Item Coding | `1.1.0` | Linked Sprint 2 checkout |
| Bench CLI / Python | `5.31.1` / `3.14.10` | |

The tagged Item Group uses `field:item_group_name` naming. The tree falls back to the document name for its node label. The correction calls the native rename implementation with merge disabled and validation and permissions enabled. The native nested-set hooks keep the tree links current. [Item Group guide](https://docs.frappe.io/erpnext/item-group), [Document API](https://docs.frappe.io/framework/user/en/api/document), [Renaming Documents](https://docs.frappe.io/erpnext/renaming-documents), [Item Group schema](https://github.com/frappe/erpnext/blob/v16.62.0/erpnext/setup/doctype/item_group/item_group.json), [tree source](https://github.com/frappe/frappe/blob/v16.63.1/frappe/desk/treeview.py), [rename source](https://github.com/frappe/frappe/blob/v16.63.1/frappe/model/rename_doc.py)

## Verification evidence

Initialization and the fast verifier scored 100/100. All 13 host tests, JavaScript syntax, and the diff check passed. Run from the repository root.

```bash
./init.sh
./scripts/verify.sh fast
python3 -B -m unittest discover -s tests -v
node --check hamers_item_coding/public/js/item_group.js
git diff --check
```

The workspace Bench is `/workspace/hamers-dev/sprint1`. Its marked disposable MariaDB site is `test_hamers_sprint1`. Set `app_repo` to the linked Hamers checkout.

```bash
bench version
bench_root="$PWD"
(cd sites && "$bench_root/env/bin/python" "$app_repo/scripts/harness/site_smoke.py" \
  test_hamers_sprint1 hamers_item_coding 16.63.1 16.62.0)
bench --site test_hamers_sprint1 migrate
bench --site test_hamers_sprint1 run-tests --module hamers_item_coding.test_item_coding
```

The read-only smoke check, migration, and all 35 integration tests passed. The tests use an operator with System Manager and Item Manager for successful corrections. They verify both role requirements, native display names, Links, baseline fields, historical replay, subsequent issuance, and rollback after the native rename and baseline update.

`bench build --apps frappe,erpnext,hamers_item_coding --force` passed after setting the isolated Bench's missing socket port. A headless Chromium check used the **Correct Title** action as a user with System Manager and Item Manager. Both POST requests returned success. The browser reached both corrected forms and verified the audit, existing Item Code, and tree. The standalone development server did not include a realtime service.

The [Frappe Semgrep rules](https://github.com/frappe/semgrep-rules/tree/81a6e3d47a328249e8ddf04c586e493dd5553002) reported eight findings across the changed Python and JavaScript files. The baseline scan reproduced all eight on the previous commit. Seven are missing annotations on pre-existing historical import API parameters. One is a functional-style check on the pre-existing host verifier map call.

## Blockers and remaining gates

The next sprint must test competing writes that might create a dependency while an Item is moving. A title correction creates an immutable old-name audit. Historical import resolves the current leaf through that audit and validates the original hash against the allocation's recorded group. A staged batch whose live Link changed needs a new preview.

## Files for the next session

- [Group title correction](hamers_item_coding/group_titles.py) contains the scoped native rename, baseline update, and historical title lookup.
- [Historical import](hamers_item_coding/historical_import.py) preserves source hashes and reservations while using the current leaf for successful imports.
- [Sprint 1 baseline](docs/hamers-sprint1-baseline.md#sprint-3-item-reclassification) describes the eligibility checks, allocator, and transaction requirements for the Item move.

## Next Session

### Recommended Next Step

Start `feat-011` for controlled Item reclassification. Follow [AGENTS.md](AGENTS.md) and check Git before running `./init.sh`.
