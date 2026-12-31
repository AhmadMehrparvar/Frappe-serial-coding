# S03: omitted native liability total

This experiment supports Frappe 16.65.0 and ERPNext 16.62.0 on the marked S00 worker only. It is not a public report endpoint.

## Native behavior

`erpnext/accounts/report/balance_sheet/balance_sheet.py:execute` calls `financial_statements.get_data` separately for Asset, Liability and Equity. It concatenates each result. `get_provisional_profit_loss` and `check_opening_balance` treat a falsey root section as zero.

In `financial_statements.py`, `get_data` returns `None` when `get_accounts` finds no accounts. Otherwise it calls `calculate_values`, `accumulate_values_into_parents`, `prepare_data`, and `filter_out_zero_value_rows`. `prepare_data` rounds period values to three decimals and uses `get_zero_cutoff` to set `has_value`. With `show_zero_values` false, the filter keeps accounts with values and their parents. If all rows are removed, the result is an empty list. `add_total_row` runs only for a nonempty result and appends the total followed by `{}`. Accounts with no entries or debit and credit activity that nets to zero may be removed. Opposite nonzero account balances can still display even if their root total nets to zero. The normal filter checks period values, not the opening balance alone. A hidden opening balance can therefore make an omitted section unsafe to treat as zero.

The native report applies company, finance-book and other filters in `set_gl_entries_by_account` and `get_accounting_entries`; it may also use Account Closing Balance after a closing voucher. The prototype first checks report and company permissions and requires full ledger scope. It rejects unsupported filters before calling native code. An incomplete, modified or row-restricted result is not proof of zero.

For the 2025 S00 fixture, 22 Liability accounts exist. The normal native section is `[]`. With zero values shown, native output has 22 account rows, a zero Liability total and a blank separator. The full normal output has Asset rows and total, a blank separator, Equity rows and total, a blank separator, an unnamed zero-profit row and the credit total. The three-year test checks the native zero-display report independently for each year.

## Fail-closed rule

After the existing S02 parser reports a missing root total, `restore_verified_liability_total` reruns native section calculations with the same authorized company, fiscal period, finance book, closing policy and filters. It requires a falsey normal Liability section and requires the native Asset and Equity sections to match the original output exactly, in order. With accounts present, it retrieves the native Liability section with `show_zero_values=1`, validates its shape and all displayed period, opening and total values as exact zero, and runs native `set_gl_entries_by_account`, `calculate_values` and `accumulate_values_into_parents` to check the unrounded per-account and parent values too. With no Liability accounts, both native Liability calls must be empty. It then supplies the verified zero total to the existing parser for validation; it does not post an amount or change the native result. Missing periods, nonzero opening or unrounded values, mismatched sections, malformed rows and native errors fail explicitly. The no-account path is covered by a mocked native account lookup, not by a separate real company.

The fallback can reject valid but ambiguous data, including tiny values rounded out by the native report. It only handles a missing Liability root; missing Asset or Equity roots remain unsupported. The parser still depends on version-specific translated native total labels after the section identity has been verified through native section data.

## Evidence

The isolated integration test covers no-posting accounts, a posted nonzero liability, a debit and credit in the same liability account that net to zero, missing/malformed output, unsupported filters, a real Guest denial and a simulated denied permission. It checks the original three-year and two-year closing scenarios in English and Persian. The no-account case is simulated. It uses two finance books and an entry in one book. All test documents and closing-voucher changes use an opt-in savepoint and are rolled back; document counts and both closing voucher statuses are checked.

With the 2026 closing voucher temporarily cancelled and a 200 IRR expense posted in 2027, expected, native and adapter values match:

| Fiscal year | Asset | Liability | Equity | Current profit | Unclosed prior profit | Credit total |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 2025 | 1000 | 0 | 1000 | 0 | 0 | 1000 |
| 2026 | 51075 | 25000 | 26000 | 75 | 0 | 51075 |
| 2027 | 51075 | 25000 | 26200 | -200 | 75 | 51075 |

Retained earnings remains `not_separately_identified`. Approved mapping, broader non-admin access tests, public integration, account coverage, contra accounts, segmented currency and native PDF remain out of scope.

Commands run from the repository root:

```sh
S03_DISPOSABLE_TEST=1 /workspace/.hamers-cloud/bench/env/bin/python -c "import frappe,unittest,sys; frappe.init(site='hamers.localhost',sites_path='/workspace/hamers-import-worker/sites'); assert frappe.conf.db_port==13317; frappe.connect(); suite=unittest.defaultTestLoader.loadTestsFromNames(['hamers_item_coding.eiva_cfo_reporting.test_s02_native_profit','hamers_item_coding.eiva_cfo_reporting.test_s03_fiscal_comparison','hamers_item_coding.eiva_cfo_reporting.test_s03_zero_liability','hamers_item_coding.eiva_cfo_reporting.test_s03_integration']); sys.exit(not unittest.TextTestRunner(verbosity=1).run(suite).wasSuccessful())"
/workspace/.hamers-cloud/bench/env/bin/python -B -m unittest hamers_item_coding.eiva_cfo_reporting.test_account_level_suggestions hamers_item_coding.eiva_cfo_reporting.test_semantic_levels hamers_item_coding.eiva_cfo_reporting.test_desktop_trial_balance hamers_item_coding.eiva_cfo_reporting.test_activity -v
PATH=/workspace/.dev-tools/bin:$PATH ./scripts/verify.sh fast
```

The first command passed 12 tests, the second passed 17 tests, and the fast verifier passed. Ruff passed for the four changed Python files. Frappe Semgrep rules scanned those four files with no findings.
