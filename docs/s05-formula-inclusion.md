# S05: financial total inclusion prototype

The non-whitelisted diagnostic is restricted to the marked disposable worker through S04. It is not connected to a public report. It requires the caller to identify an explicit final reference and native comparison total for each of Asset, Liability and Equity. Those target meanings are caller-supplied and not financially approved. S04 checks company, template, fiscal year, finance book, permitted fields and full ledger scope before any account data is returned. The diagnostic supports one complete fiscal year per call; compare years by independent calls. Other analytical filters are rejected.

## Installed native behavior

In ERPNext 16.62.0, `FinancialReportEngine` uses `DataCollector._parse_account_filter` for each Account Data row. `DataCollector.collect_all_data` sums individual account values by reference code, applying each Account Data row's `reverse_sign`. `DependencyResolver` orders calculated rows using the dependency graph in `DependencyValidator`. `FormulaCalculator.evaluate_formula` validates with `CalculationFormulaValidator`, calls `frappe.safe_eval` per period and applies the calculated row's `reverse_sign`; it rounds each calculated row using native currency precision. Native formula context contains reference codes and `abs`, `round`, `min`, `max`, `sum`, `sqrt`, `pow`, `ceil` and `floor`. Native validation permits numerical formulas and tests expressions with dummy values. Native evaluation catches errors or division by zero and returns zero, so a returned zero alone is not evidence that a formula ran successfully.

Hidden calculation rows are processed and can contribute through references. Column Break and Section Break organize display segments, not financial arithmetic. Standard Balance Sheet `get_provisional_profit_loss`, `get_unclosed_profit_loss` and closing-voucher logic are separate from template Account Data and Calculated Amount rows. A template's Income/Expense formula or Custom API is not automatically equivalent to those native special rows.

## Proof boundary

The prototype uses native selection and native row balances, plus a structural AST walk for references, unary signs, addition and subtraction. It records every path and effective signed coefficient. It does not evaluate financial amounts using that walk. Numeric values come from the native `DataCollector`, native `FormulaCalculator` validation and context, `frappe.safe_eval`, Frappe `rounded`, and the S02/S03 independent Balance Sheet baseline. The wrapper uses the native successful rounding path without `flt` or FormulaCalculator exception-to-zero fallbacks. Referenced zero-valued calculated dependencies are evaluated in the native dependency order. Native dependency validation and processing order are checked against every path. Disabled templates, hidden final targets and final targets hidden by the native zero-display rule are not verified. Native totals, source account values and precision must reconcile before an `included_once` path is marked `financial_total_inclusion = verified`.

The target's source roots must match its explicitly supplied native target. Cross-category, unknown/empty sources, P&L sources, Custom APIs, unsupported account selections, missing or duplicate references, cycles and unsupported expression forms are not verified. Multiplication, division, nonzero constants, function calls and other native expressions are deliberately unsupported by the structural proof. Source values with more precision than native formula rounding permits are not verified. The proof rejects expressions longer than 4,096 characters, reference depth of 32, expression depth of 16 or more, and paths exceeding 4,096 traversal steps. Unknown source or native errors are not converted into fabricated zero. Effective `A+A-A` is one; `A+A` is two; `A-A` is zero. Selection overlap remains a separate finding even if an expression could offset it. This does not certify target selection, the complete statement, financial intent, or profit/retained-earnings mapping.

## Evidence

The opt-in test uses temporary in-memory template rows and worker-only savepoint transactions. The actual PoC was also inspected with explicit experimental `GTA` and `GTL` targets. Cash's Asset path reconciled; the Capital Stock credit-side path remained not verified because P&L sources are not independently certified. Direct execution of native FinancialReportEngine for the closed 2027 fixture returned GTA 51,275, GTL 51,275 and the PoC PROFIT row 75 IRR, while the independent native Balance Sheet reported current profit 0 and unclosed prior profit 0. The apparently balanced totals therefore do not establish correct profit treatment. S04 selection findings still apply: in 2026 the PoC selected 5 and omitted 32 of 37 relevant posting accounts.

| Acceptance case | Expected and observed |
| --- | --- |
| Once | covered once, included once and verified when native account and target totals agree |
| Source absent from final formula | `not_in_final_total`, not verified |
| `A+A` | `repeated`, coefficient 2, not verified |
| Nested subtotal `SUB=A; AT=SUB` | included once; hidden source still contributes |
| `A-A` / `A+A-A` | `cancelled` coefficient 0 / included once coefficient 1 |
| Parent/direct and separate row overlap | selection overlap and `overlapping_sources` |
| Contra asset | -10 IRR retained; Asset target 51,265 IRR matches native |
| Unsupported function, missing reference, cycle | ambiguous / not verified; native validation rejects a cycle and missing reference |
| Hidden or disabled final target | not verified or explicitly rejected; hidden source rows remain usable |
| Native formula evaluation exception | explicit `native_formula_execution_failed`, not zero |
| Zero closing with debit and credit turnover | 0 closing balance, correctly selected and included |
| Years 2025, 2026, 2027 | independent native and template targets: 1,000 / 51,075 / 51,275 IRR |
| Current loss and unclosed prior profit | native -10 / 75 IRR; template profit path remains not verified |
| Company isolation | `_Test Company` identities remain separate; S03 baseline is unavailable there |
| Permission | real Guest and an enabled non-admin system user lacking GL access were denied without a fixture account identifier; row-restricted financial role NOT TESTED |

A selected test finance book was checked with default entries. The S02/S03 regression suite separately covers closed and unclosed years and the -200/75 scenarios. The worker has one enabled non-admin system user; it lacks GL Entry permission and does not have an Accounts User or Accounts Manager role. No non-company user-permission restriction was present, so a representative row-restricted financial role remains untested. No quarterly or other multi-period-per-call test was performed. No actual user permissions or production data were changed.

Commands run from the repository root:

```sh
S05_DISPOSABLE_TEST=1 /workspace/.hamers-cloud/bench/env/bin/python -c "import frappe,unittest,sys; frappe.init(site='hamers.localhost',sites_path='/workspace/hamers-import-worker/sites'); assert frappe.conf.db_port==13317; frappe.connect(); suite=unittest.defaultTestLoader.loadTestsFromNames(['hamers_item_coding.eiva_cfo_reporting.test_s05_formula_paths','hamers_item_coding.eiva_cfo_reporting.test_s05_formula_integration']); sys.exit(not unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful())"
S04_DISPOSABLE_TEST=1 /workspace/.hamers-cloud/bench/env/bin/python -c "import frappe,unittest,sys; frappe.init(site='hamers.localhost',sites_path='/workspace/hamers-import-worker/sites'); assert frappe.conf.db_port==13317; frappe.connect(); suite=unittest.defaultTestLoader.loadTestsFromName('hamers_item_coding.eiva_cfo_reporting.test_s04_coverage_integration'); sys.exit(not unittest.TextTestRunner(verbosity=1).run(suite).wasSuccessful())"
S03_DISPOSABLE_TEST=1 /workspace/.hamers-cloud/bench/env/bin/python -c "import frappe,unittest,sys; frappe.init(site='hamers.localhost',sites_path='/workspace/hamers-import-worker/sites'); assert frappe.conf.db_port==13317; frappe.connect(); suite=unittest.defaultTestLoader.loadTestsFromNames(['hamers_item_coding.eiva_cfo_reporting.test_s02_native_profit','hamers_item_coding.eiva_cfo_reporting.test_s03_fiscal_comparison','hamers_item_coding.eiva_cfo_reporting.test_s03_zero_liability','hamers_item_coding.eiva_cfo_reporting.test_s03_integration']); sys.exit(not unittest.TextTestRunner(verbosity=1).run(suite).wasSuccessful())"
/workspace/.hamers-cloud/bench/env/bin/python -B -m unittest hamers_item_coding.eiva_cfo_reporting.test_account_level_suggestions hamers_item_coding.eiva_cfo_reporting.test_semantic_levels hamers_item_coding.eiva_cfo_reporting.test_desktop_trial_balance hamers_item_coding.eiva_cfo_reporting.test_activity -v
PATH=/workspace/.dev-tools/bin:$PATH ./scripts/verify.sh fast
python3 -B -m unittest discover -s tests -v
```

The final S05 command passed 5 tests. The S04 integration passed, S02/S03 passed 12 tests, the financial regressions passed 17 tests, the harness suite passed 13 tests, and the fast verifier passed. Frappe Semgrep reported no findings in the new app files; scanning the changed harness file also reported its pre-existing `map(str, targets)` style finding on an unchanged line.
