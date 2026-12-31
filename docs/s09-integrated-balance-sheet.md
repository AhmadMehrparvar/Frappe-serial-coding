# S09: isolated two-sided view in the Eiva report

## Scope

Status: PARTIAL. The existing `Eiva Semantic Balance Sheet` report has a second, explicitly unapproved two-sided test view. The default semantic view keeps its previous backend path. The new view calls the S02–S08 native-backed prototype and requires its disposable marker, site `hamers.localhost`, database port 13317, `S00 Synthetic IRR` company, and experimental `S07 UNAPPROVED Preview` template. It is not enabled for HamersPlasma or a live site. Its A, L, E, NP, UP, GTA and GTL references are not CFO-approved.

The report UI preserves the existing Frappe query-report route. It hides and temporarily saves the existing semantic and analytical filters when the two-sided view is selected. It restores them when returning to the semantic view. The server independently rejects unsupported or unknown filters. The S08 report, company, role, full-ledger and template checks remain. No account data, approved mappings or permissions were changed.

The template has root-level Asset, Equity and Liability selections only. It cannot prove a current/non-current split. The new view explicitly says that split and semantic-level mappings are NOT EVALUATED. It does not invent category balances or retained earnings. The existing semantic report retains its approved-level projection and uncovered/ambiguous reporting. The two-sided view does not support account-level selection or account drilldown.

## Filters

| Filter | Two-sided view | Existing view |
| --- | --- | --- |
| Company | S00 Synthetic IRR only; tested | Preserved |
| Comparison fiscal years | One to three complete consecutive fiscal years; tested | Not used |
| Fiscal year and start/end date | Rejected; periods come from Fiscal Year records | Preserved |
| Finance Book and include-default-book entries | Tested with synthetic books A/B and with default entries included or excluded | Preserved |
| Currency | Company currency only, IRR tested; presentation currency rejected | Preserved |
| Account level and account scope | Rejected; semantic mapping NOT EVALUATED | Preserved |
| Voucher type, subtype, category and source range | Rejected | Preserved |
| Ledger number range | Rejected; no such filter in the current Balance Sheet UI | Not available in this report |
| Cost center, project and accounting dimensions | Rejected | Preserved |

No global voucher-number range is implemented. Unsupported filter keys are rejected even if supplied by a caller instead of the UI.

## Financial evidence

All values are synthetic IRR. Each prototype figure matched a separate native ERPNext Balance Sheet calculation for the same scope.

| Fiscal year and condition | Assets | Liabilities | Equity | Current profit | Unclosed prior profit | Credit total |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 2025 closed | 1000 | 0 | 1000 | 0 | 0 | 1000 |
| 2026 closed | 51075 | 25000 | 26075 | 0 | 0 | 51075 |
| 2027 closed | 51275 | 25000 | 26275 | 0 | 0 | 51275 |
| 2027, prior year unclosed and current loss | 51075 | 25000 | 26200 | -200 | 75 | 51075 |

S06 integration tests call the S09 report adapter inside a rollback-only synthetic transaction. The 2025–2027 totals and -200/75 rows matched. Omitted and overlapping selections produced visible NOT VERIFIED statuses. An unsupported expression stopped with an explicit error. The S04/S08 tests cover missing and ambiguous semantic mappings in the existing diagnostic. They are not represented as evaluated in the new view.

For report-grid and native Excel compatibility, verified Decimal amounts are converted to numeric float cells only if their decimal value round-trips and has at most 15 significant digits. Other values stop with an error. This avoids silently exporting a rounded number, but is a limit for very large amounts.

## Permissions and output

Browser tests used temporary Accounts Manager users without System Manager. Authorized English and Persian users reached the report and the three-year comparison. A user without finance permission, a row-restricted user, and a user authorized only for another company each received HTTP 403 from the report API. Temporary users, User Permissions and sessions were removed. The report retains the S08 full-company ledger requirement.

The native Frappe query-report Excel path generated a three-year XLSX. The values 51075 and 51275 were numeric cells, and the unapproved warning was present. Frappe's report-print page displayed the totals, unapproved warning and IRR without a false USD symbol. The Frappe server PDF endpoint returned HTTP 500 because `wkhtmltopdf` is absent. Browser-generated PDF is not evidence that the server PDF path works.

Persian RTL placed assets on the right. English LTR, report-mode switching, navigation to Account Ledgers, visible primary filters, and a narrow viewport were checked in the isolated browser. Screenshots and the synthetic XLSX are stored outside the repository in `/workspace/s09-evidence/`.

## Live-site plan and remaining work

Do not deploy this experimental branch to the live site. The preview has a strict synthetic-site guard and does not provide production company configuration. Before any future deployment, confirm the live site and app revision. Take a site database and files backup with the supported Bench or hosting-provider method, verify that it can be restored, and record its reference. Review company-specific approved account-category coverage, template references, profit policy, retained-earnings mapping, semantic-level integration, filters, permissions, Persian and English print layout, server PDF dependency, and real-company read-only reconciliation.

S09 introduces no DocType schema or data patch. The report script, Python adapter, public JavaScript and translation file must be deployed together. Check the target site's Frappe/ERPNext versions and app build instructions before clearing cache or restarting workers. If rollback is needed, preserve any unrelated local work, return the app to `a3cb91cd9bf7246c763af51609e82bdaeb705207`, rebuild assets if the target installation uses bundled assets, clear only the target site's cache and restart its workers. Restore the verified backup only if a separate data change requires it.

## Checks

The combined S02–S09 disposable suite passed 39 tests. A later focused run of the S06 and S09 tests passed 11 tests after adding the integrated finance-book checks. These tests use rollback-only synthetic postings and compare the S09 output with S06 and native results. The exact combined command is:

```sh
S03_DISPOSABLE_TEST=1 S04_DISPOSABLE_TEST=1 S05_DISPOSABLE_TEST=1 S06_DISPOSABLE_TEST=1 S08_DISPOSABLE_TEST=1 /workspace/.hamers-cloud/bench/env/bin/python -u - <<'PY'
import frappe, unittest, sys
frappe.init(site='hamers.localhost', sites_path='/workspace/hamers-import-worker/sites')
assert frappe.conf.db_port == 13317
frappe.connect()
names = ['test_s02_native_profit', 'test_s03_fiscal_comparison', 'test_s03_zero_liability', 'test_s03_integration', 'test_s04_coverage_integration', 'test_s05_formula_paths', 'test_s05_formula_integration', 'test_s06_two_sided', 'test_s07_currency_metadata', 'test_s07_preview', 'test_s07_output', 'test_s08_permissions', 'test_s09_balance_sheet']
suite = unittest.defaultTestLoader.loadTestsFromNames(['hamers_item_coding.eiva_cfo_reporting.' + n for n in names])
sys.exit(not unittest.TextTestRunner(verbosity=1).run(suite).wasSuccessful())
PY
```

`PATH=/workspace/.dev-tools/bin:$PATH ./scripts/verify.sh fast`, targeted Ruff and JavaScript syntax checks, and Frappe Semgrep passed. The browser restored the prior fiscal year, dates, subsidiary level, and Payment Entry filter after switching back to the existing semantic view. The browser also loaded Account Ledgers after leaving this report. These checks do not prove every existing filter combination or real-company accounting data.
