# S06: isolated two-sided native profit prototype

## Scope and baseline

The starting checkout was clean at `3159a78`. The installed versions are Frappe 16.65.0 and ERPNext 16.62.0. All database work used the marked disposable `hamers.localhost` worker, MariaDB port 13317, and `S00 Synthetic IRR`. The test creates a native Financial Report Template and synthetic journal entries inside a savepoint and rolls them back. It checks document counts and restores the closing voucher. No real company, approved mapping, permissions or core code is changed.

`s06_two_sided.execute_prototype` is not whitelisted or connected to the public report. The caller must explicitly supply seven distinct experimental references: Asset, Liability and Equity Account Data rows; current and unclosed profit placeholders; and the Asset and credit grand totals. These references and their business meanings are not CFO-approved. Only complete consecutive fiscal years and the existing S03 finance-book options are supported. Cost center, project, dimensions, presentation currency and other analytical filters are rejected rather than ignored.

## Native calculation and presentation path

For each fiscal year, S03 calls the standard ERPNext `balance_sheet.execute` independently. Native `get_data`, `get_provisional_profit_loss`, `check_opening_balance` and `get_unclosed_profit_loss` produce its result. S02 validates the version, row ordering, period fields, totals and legitimate unnamed zero or absent unclosed row. S03 returns each year's Asset, Liability, Equity, current profit, unclosed profit, credit total and row-identity status. Retained earnings remains `not_separately_identified`.

S04 account selection and S05 formula-path checks run independently on the same template, company, fiscal year and book. Their findings remain separate. The isolated bridge uses `FinancialReportEngine._initialize_context`, `collect_financial_data`, native `DependencyResolver`/`RowProcessor` behavior and `DataFormatter`. An app-owned RowProcessor subclass supplies the already validated S02/S03 current and unclosed values to two visible Calculated Amount placeholders whose stored formula is exactly `0`. It does not use a Custom API row, change native calculations, or write accounting data. Other formulas are restricted to S05's already proven addition/subtraction syntax. They use native `FormulaCalculator` validation and context, `frappe.safe_eval`, and Frappe's `rounded` primitive; unlike native `flt` and FormulaCalculator's exception handler, failures are not converted to zero. S05 was corrected to evaluate a referenced zero-valued calculated dependency in native order, without broadening the allowed expression language.

The bridge verifies source account balances against S05, checks that the template snapshot has not changed, checks native segment positions and grand-total alignment, and validates each role amount against the independent native report. It traces profit placeholder paths separately: one positive occurrence in the credit total and none in the Asset total is required. Repeated paths with effective coefficient one are reported as `net_once_multiple_paths`, not automatically called double counting, but remain not verified pending a policy decision. Unsupported formulas, Custom API rows, hidden placeholders, ambiguous references, insufficient precision and mismatched native values cannot produce a PASS.

Results carry separate `selection_coverage`, original S05 `formula_inclusion.status`, S06 `formula_inclusion.integrated_status`, `native_profit_semantics`, and `overall_readiness`. When profit is nonzero, S05 can correctly report `NOT VERIFIED` because it sees zero placeholders; S06 does not overwrite that finding. The integrated check may pass only after validating those placeholder paths, each account source, the injected native values and the actual final totals. `overall_readiness = PASS` is scoped to the isolated numeric and native segment structure, not production. Output separately marks currency metadata NOT VERIFIED and RTL screen rendering, print, PDF and Excel NOT TESTED.

## Financial acceptance evidence

All amounts are IRR. Unless otherwise stated, expected, independently executed native and prototype values were equal and the reconciliation difference was 0. Equity is the native Equity section before the separately shown profit rows; it is not labelled retained earnings.

| Scenario | Asset | Liability | Equity | Current profit | Unclosed prior profit | Credit total |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| F/G: 2025 closed, unnamed zero | 1000 | 0 | 1000 | 0 | 0 | 1000 |
| C/F: 2026 after closing | 51075 | 25000 | 26075 | 0 | 0 | 51075 |
| C/E/F: 2027 after prior closing | 51275 | 25000 | 26275 | 0 | 0 | 51275 |
| A: 2026 before closing | 51075 | 25000 | 26000 | 75 | 0 | 51075 |
| B: 2027 with 2026 unclosed | 51275 | 25000 | 26200 | 0 | 75 | 51275 |
| D: 2027 loss and unclosed prior | 51075 | 25000 | 26200 | -200 | 75 | 51075 |
| H: add contra depreciation -10 | 51065 | 25000 | 26200 | -210 | 75 | 51065 |
| Book A: add book-specific expense 5 | 51067 | 25000 | 26207 | -215 | 75 | 51067 |
| Book B: same period, excludes A entry | 51072 | 25000 | 26207 | -210 | 75 | 51072 |

For C/E, the 75 IRR from the previous period is already included in the native Equity total after closing; the current and unclosed profit rows are both zero. The bridge does not add the 75 again. For B, the native current zero row is named because an unclosed row exists; S02 reports both as named. For G, S02 reports `validated_unnamed_zero` and `validated_absent_zero`.

| Negative scenario | Expected and observed result |
| --- | --- |
| I: selected Prepaid 7 omitted from final Asset formula | selection PASS; native Asset/credit 51072, prototype Asset total 51065, difference -7; overall NOT VERIFIED |
| J: Cash selected by two source rows | overlap count 1; native Asset/credit 51072, prototype Asset total 77147, difference 26075; NOT VERIFIED |
| J: Asset source repeated in formula | selection PASS; native Asset/credit 51072, prototype Asset total 102144, difference 51072; NOT VERIFIED |
| J: current profit -210 repeated twice | native Asset/credit 51072, prototype credit 50862, difference 210; `duplicated`; NOT VERIFIED |
| Current profit -210 omitted | native Asset/credit 51072, prototype credit 51282, difference -210; `omitted`; NOT VERIFIED |
| Unsupported `abs`, native exception, rounding failure | no fabricated zero; unsupported expression gives NOT VERIFIED without presentation, exceptions stop explicitly |

For every negative 2027 scenario above, the independent native Asset/Liability/Equity/current/unclosed/credit tuple was 51072 / 25000 / 26207 / -210 / 75 / 51072. In the omission case the prototype source tuple was 51065 / 25000 / 26207 / -210 / 75; in the other negative cases its first five source values matched the native tuple. The differing final values are shown above.

Native `DataFormatter` output was checked for both segment columns, profit values and aligned grand-total cells in English and Persian sessions. These are structured-output tests, not screenshots or browser RTL validation. Two temporary finance books and a book-specific posting were checked. Guest and an existing non-admin user lacking GL access were denied. A representative row-restricted financial user was unavailable and remains NOT TESTED.

## Test commands

Run from the repository root, against the marked worker only:

```sh
S06_DISPOSABLE_TEST=1 /workspace/.hamers-cloud/bench/env/bin/python -c "import frappe,unittest,sys; frappe.init(site='hamers.localhost',sites_path='/workspace/hamers-import-worker/sites'); assert frappe.conf.db_port==13317; frappe.connect(); suite=unittest.defaultTestLoader.loadTestsFromName('hamers_item_coding.eiva_cfo_reporting.test_s06_two_sided'); sys.exit(not unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful())"
S03_DISPOSABLE_TEST=1 S04_DISPOSABLE_TEST=1 S05_DISPOSABLE_TEST=1 /workspace/.hamers-cloud/bench/env/bin/python -c "import frappe,unittest,sys; frappe.init(site='hamers.localhost',sites_path='/workspace/hamers-import-worker/sites'); assert frappe.conf.db_port==13317; frappe.connect(); suite=unittest.defaultTestLoader.loadTestsFromNames(['hamers_item_coding.eiva_cfo_reporting.test_s02_native_profit','hamers_item_coding.eiva_cfo_reporting.test_s03_fiscal_comparison','hamers_item_coding.eiva_cfo_reporting.test_s03_zero_liability','hamers_item_coding.eiva_cfo_reporting.test_s03_integration','hamers_item_coding.eiva_cfo_reporting.test_s04_coverage_integration','hamers_item_coding.eiva_cfo_reporting.test_s05_formula_paths','hamers_item_coding.eiva_cfo_reporting.test_s05_formula_integration']); sys.exit(not unittest.TextTestRunner(verbosity=1).run(suite).wasSuccessful())"
/workspace/.hamers-cloud/bench/env/bin/python -B -m unittest hamers_item_coding.eiva_cfo_reporting.test_account_level_suggestions hamers_item_coding.eiva_cfo_reporting.test_semantic_levels hamers_item_coding.eiva_cfo_reporting.test_desktop_trial_balance hamers_item_coding.eiva_cfo_reporting.test_activity -v
PATH=/workspace/.dev-tools/bin:$PATH ./scripts/verify.sh fast
python3 -B -m unittest discover -s tests -v
```

The combined S02–S06 worker suite passed 23 tests; the final S06-only run passed 6 tests after the source-consistency guard and Custom API rejection test were added. Finance regressions passed 17 tests, the harness suite passed 13 tests, and `./scripts/verify.sh fast` passed. Frappe Semgrep scanned the changed app files without findings. Its combined scan also reported the existing `map(str, targets)` style finding on an unchanged line of `scripts/harness/verify.py`. If the native presentation collector's source account balances no longer match the earlier authorized validation, the bridge now returns NOT VERIFIED without an amount table. Unsupported Account Data rows are returned as diagnostics.
