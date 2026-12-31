# S08: finance access to the isolated preview

## Cause and scope

S04 `inspect_coverage` required read access to the complete Eiva CFO Reporting Settings document. `_company_accounts` then read its account-level child table. The installed settings DocType grants read and write only to System Manager. S05 and S06 called S04, so an Accounts Manager could pass the report and ledger checks but could not run the preview.

The native Account Data coverage and S05 formula checks do not use semantic account levels. S06 now asks S04 to build its account ancestry from permission-checked, company-filtered Account records without reading the settings document. The ancestry check remains active. Direct S04 and S05 calls retain their prior default semantic behavior and require settings read permission. The preview marks semantic mapping `NOT EVALUATED` in the API, screen, spreadsheet and print output. It does not claim semantic mappings were checked. The existing report-enabled flag remains checked. No voucher categories or settings rows are returned to the user.

The existing report, company, Finance Book, Fiscal Year, Financial Report Template, GL Entry, and full-ledger checks remain in force. Users with account or other non-company restrictions are denied. Excel also checks GL Entry export permission. Print checks GL Entry print permission. The disabled PDF endpoint checks preview access before returning its unavailable error. No Doctype permissions, roles or core files changed.

## Disposable browser evidence

All temporary users had no System Manager role. They were created only on the marked `hamers.localhost` worker with MariaDB port 13317. They, their User Permission records, and their test sessions were removed after the test. The browser called the real page, API, Excel, print and disabled PDF endpoints. Direct settings reads used `frappe.client.get`.

| Test user | Page | API | Settings | Excel | Print | Disabled PDF |
| --- | --- | --- | --- | --- | --- | --- |
| Accounts Manager, complete company ledger | 200 | 200 | 403 | 200 | 200 | 417 unavailable |
| No finance/report role | 403 | 403 | 403 | 403 | 403 | 403 |
| Accounts Manager, Account permission limited to GL Entry | 403 | 403 | 403 | 403 | 403 | 403 |
| Accounts Manager, permitted only for another company | 403 | 403 | 403 | 403 | 403 | 403 |

The authorized user saw assets 51075 IRR for 2026 and `NOT EVALUATED` for semantic mapping. The settings DocType did not grant that user read or write permission. The API did not return per-account diagnostic records. The restricted case was also tested directly and returned the explicit full-ledger requirement. A denied user did not receive the report amount.

## Financial tests and limits

The existing S02–S07 integration suite checks independent fiscal years, -200 current loss with 75 unclosed profit, the closed-year case, missing accounts, overlapping selections, formula failures, and unsupported filters. The S06 regression now also checks the semantic status and that account mapping diagnostics are not presented as evaluated. The S08 disposable test checks the four roles and makes the full settings-document read fail if the preview tries it.

The preview remains synthetic and is not financially approved. Semantic mappings are not evaluated in this path. Actual EUR, native Desk report output, configured server PDF, finance users with restricted rows, and integration into the public Eiva report remain open. No access is granted to partial financial statements.

The combined S02–S08 worker suite passed 35 tests. The checked closed-year totals were 1000, 51075, and 51275 IRR for 2025, 2026, and 2027. The rollback-only loss case returned assets 51075, current loss -200, unclosed prior profit 75, and credit total 51075. The native and prototype values matched. Missing, overlapping, and duplicated formula cases remained NOT VERIFIED. Unsupported filters raised an error. The isolated test restored its synthetic data.

The combined test command was:

```sh
S03_DISPOSABLE_TEST=1 S04_DISPOSABLE_TEST=1 S05_DISPOSABLE_TEST=1 S06_DISPOSABLE_TEST=1 S08_DISPOSABLE_TEST=1 /workspace/.hamers-cloud/bench/env/bin/python -u - <<'PY'
import frappe, unittest, sys
frappe.init(site='hamers.localhost', sites_path='/workspace/hamers-import-worker/sites')
assert frappe.conf.db_port == 13317
frappe.connect()
names = ['test_s02_native_profit', 'test_s03_fiscal_comparison', 'test_s03_zero_liability', 'test_s03_integration', 'test_s04_coverage_integration', 'test_s05_formula_paths', 'test_s05_formula_integration', 'test_s06_two_sided', 'test_s07_currency_metadata', 'test_s07_preview', 'test_s07_output', 'test_s08_permissions']
suite = unittest.defaultTestLoader.loadTestsFromNames(['hamers_item_coding.eiva_cfo_reporting.' + n for n in names])
sys.exit(not unittest.TextTestRunner(verbosity=1).run(suite).wasSuccessful())
PY
```

A later focused S08 test also confirmed that direct S04 semantic coverage still rejects this finance user, and that the preview does not call `frappe.get_single` for the settings document. `./scripts/verify.sh fast`, 13 harness tests and Frappe Semgrep passed. The security scanner allows only the reviewed S08 test savepoint in its named test function.
