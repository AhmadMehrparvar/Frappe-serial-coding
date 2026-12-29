# S04: account coverage prototype

The validator is a non-whitelisted, read-only function for the marked disposable worker. It allows only `S00 Synthetic IRR` and `_Test Company`. It is not connected to a public report. It checks report, template, company, fiscal year, finance book, ledger scope and field permissions before it reads account identities or balances. It supports one complete fiscal year, company currency, native closing-balance scope and optional finance book/default-book entries. Other requested filters are rejected. Only Asset, Liability and Equity posting accounts are in scope. Retained earnings remains not separately identified.

## Native baseline

The installed `financial_report_template.js:show_accounts_tree` sends Account Data rows to `financial_report_engine.py:get_filtered_accounts`. `DataCollector.get_filtered_accounts` combines their filters with OR and selects distinct enabled posting account names. The UI offers missing and filtered trees. It does not retain row-to-account multiplicity. In the actual S00 fixture, a row filtering `parent_account = Cash In Hand - S00` and a row filtering `name = Cash - S00` each selected `Cash - S00`; the native union returned that account only once. The native DataCollector also produced the same Cash balance in each row summary, confirming that the two selections can both contribute to a formula. The parent condition matches immediate parent only; it is not descendant expansion. A filter naming a group itself does not select that group because native selection excludes groups. `Calculated Amount` rows are not Account Data rows and do not select accounts.

The existing `Eiva Iranian Balance Sheet - PoC` contains Asset selectors for Capital Equipment and Cash; Equity selector for Capital Stock; Liability selectors for Secured Loans and Accrued Expenses; hidden Income and Expense selectors; and calculated totals. At 2026 year end, the in-scope native-style account selection covered 5 of 37 posting accounts once and omitted 32. The omitted `Retained Earnings - S00` account had a native Balance Sheet amount of 75 IRR. This is coverage evidence, not an approved retained-earnings mapping. Income and Expense selectors are outside the Asset/Liability/Equity coverage population. The validator does not certify their profit formula.

## App-level behavior

`s04_account_coverage.inspect_coverage` uses the native `FilterExpressionParser` and `DataCollector._parse_account_filter` for each Account Data row. It records each matching row, its reference, index, hidden flag, sign flag and balance type. A posting account is `covered_once`, `uncovered`, `overlap` or `ambiguous`. A disabled account, an opaque Custom API row, unsupported or invalid filter, null operand, invalid reference, unknown row type, non-closing selected row or invalid account ancestry prevents an unqualified coverage result. The report retains known selected rows even when the status is ambiguous. Missing or duplicate semantic account levels are reported separately and do not invent a classification or change account coverage.

Amounts use native Balance Sheet per-account calculations, before aggregating parents. They include both signed debit-minus-credit and native Balance Sheet sign conventions; no amount is deducted or balanced. Zero-balance accounts remain in the coverage population. Filters use a restricted allowlist of account fields; other conditions are marked ambiguous rather than silently ignored. Calculated rows do not create a duplicate merely by referring to a source row. The validator does not evaluate whether a calculated formula includes, excludes, multiplies or repeats a source row, and cannot certify report totals or business intent. The result explicitly labels its assurance `account_selection_only` and every account has `financial_total_inclusion = not_verified`. Hidden and repeated rows are flagged without assuming they are errors. A future exception policy must identify the account, rows, period, reason, approver, approval date and expiry; finance must approve it before it can affect acceptance.

## Test evidence

The opt-in integration test uses in-memory template row variants and temporary journal entries inside a worker-only savepoint. It restores the savepoint and checks document counts. It observed:

| Case | Expected and actual |
| --- | --- |
| One root filter and a calculated subtotal | 37 posting accounts covered exactly once; subtotal creates no overlap |
| Omitted Prepaid Expenses | `uncovered`, native Asset amount 7 IRR |
| Parent and direct Cash filters | `overlap`, both source references recorded; native coverage union shows one Cash |
| Broad Asset filter plus Capital Equipment | `overlap`, affected native Asset amount 25,000 IRR |
| Accumulated Depreciation | native Asset amount -10 IRR |
| Zero balance and offsetting turnover | both remain in coverage; investment debit 12, credit 12 and ending amount 0 |
| Same account label across companies | Cash - _TC selected only in `_Test Company`; Cash - S00 excluded |
| Missing/ambiguous semantic mapping | missing on real S00 path; duplicate-level ancestry simulated and marked ambiguous independently of coverage |
| Opaque API, invalid field and null operand | accounts marked ambiguous |
| Guest and simulated row restriction | rejected before account balance read; no account identifier in the Guest exception |

With temporary Prepaid 7 and depreciation -10 postings, the individual Asset balances sum to 51,272 IRR, matching the independently executed native Balance Sheet. Liability and Equity account sums also match their native sections, and the native totals reconcile. The actual PoC's full calculated totals were not revalidated in this sprint.

Commands run from the repository root:

```sh
S04_DISPOSABLE_TEST=1 /workspace/.hamers-cloud/bench/env/bin/python -c "import frappe,unittest,sys; frappe.init(site='hamers.localhost',sites_path='/workspace/hamers-import-worker/sites'); assert frappe.conf.db_port==13317; frappe.connect(); suite=unittest.defaultTestLoader.loadTestsFromName('hamers_item_coding.eiva_cfo_reporting.test_s04_coverage_integration'); sys.exit(not unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful())"
S03_DISPOSABLE_TEST=1 /workspace/.hamers-cloud/bench/env/bin/python -c "import frappe,unittest,sys; frappe.init(site='hamers.localhost',sites_path='/workspace/hamers-import-worker/sites'); assert frappe.conf.db_port==13317; frappe.connect(); suite=unittest.defaultTestLoader.loadTestsFromNames(['hamers_item_coding.eiva_cfo_reporting.test_s02_native_profit','hamers_item_coding.eiva_cfo_reporting.test_s03_fiscal_comparison','hamers_item_coding.eiva_cfo_reporting.test_s03_zero_liability','hamers_item_coding.eiva_cfo_reporting.test_s03_integration']); sys.exit(not unittest.TextTestRunner(verbosity=1).run(suite).wasSuccessful())"
/workspace/.hamers-cloud/bench/env/bin/python -B -m unittest hamers_item_coding.eiva_cfo_reporting.test_account_level_suggestions hamers_item_coding.eiva_cfo_reporting.test_semantic_levels hamers_item_coding.eiva_cfo_reporting.test_desktop_trial_balance hamers_item_coding.eiva_cfo_reporting.test_activity -v
PATH=/workspace/.dev-tools/bin:$PATH ./scripts/verify.sh fast
python3 -B -m unittest discover -s tests -v
```

The S04 integration test passed; the S02/S03 group passed 12 tests; financial regressions passed 17 tests; the harness suite passed 13 tests; and the fast verifier passed. Ruff passed on changed Python files. Frappe Semgrep had no findings in the two new app files; including `scripts/harness/verify.py` reported the pre-existing `map(str, targets)` style finding on an unchanged line. The scoped savepoint entry in that harness file was reviewed for the opt-in worker test. Representative non-admin financial roles, public integration, accounting exceptions, retained earnings, segmented currency and native print/PDF remain unverified.
