# Upgrade candidate for an existing main installation

The candidate branch is `codex/eiva-cfo-main-upgrade`. It combines
`main` at `2827a16357db5618ae9f054ae52aef330dc30161` with the demo at
`c303e182ee39fc5adb29bd039095db8798afc1c2`. The app ID remains
`hamers_item_coding`. The native collapsed filters remain in all three
reports. Clearing advanced filters preserves the Balance Sheet view and
comparison years. The two-sided view still requires the disposable site
and explicit synthetic configuration.

## Upgrade rehearsal

The marked worker used Frappe 16.65.0, ERPNext 16.62.0, MariaDB and app
1.2.0. The existing worker had previously run the demo. For the rehearsal,
the exact `main` source tree was loaded and migrated first. The candidate
source was loaded and migrated next. Both used the same installed app and
database. This was a code upgrade on the test worker, so it does not prove
compatibility with older schemas or a specific local installation.

The SQL dump and site files archive passed integrity checks before
migration. Complete row fingerprints matched before the baseline migration,
after it and after the candidate migration.

| Table | Rows |
| --- | ---: |
| Company | 22 |
| Account | 2,109 |
| GL Entry | 22 |
| Item | 3 |
| Item Group | 8 |
| HPI Code Allocation | 3 |

The test used `bench --site hamers.localhost migrate --skip-search-index`
and `bench build --app hamers_item_coding` through the Frappe CLI with
the isolated worker's app and sites paths. The quick Harness checks and
13 host tests passed. All 57 Item Coding integration tests passed after
removing a blank record from the Persian translation CSV. The
S02–S09, semantic reporting, source subtype and account-level suggestion
suite passed all 60 tests. The protected row fingerprints still matched
after both suites.

Chromium opened the comparison with Accounts Manager users without System
Manager, in English LTR and Persian RTL. Clearing filters preserved all
three comparison years. Returning to the semantic view restored the legacy
filters. Both sides matched the expected synthetic balances of 1,000,
51,075 and 51,275 IRR. Native Excel returned numeric cells and the
unapproved warning. Native Print Preview showed the expected total and
warning.

Unauthorized, account-restricted and other-company users received 403 from
both report and Excel endpoints. Chromium also switched the Persian Trial
Balance formats in the order two, four, six, two, six and checked the
matching grouped headers. Native Excel and Print Preview for Trial Balance
and Account Ledgers both included the expected 50,165 IRR turnover. Excel
stored it as a number. The temporary browser test users and sessions were
removed.

Report PDF returned HTTP 500 on this worker because `wkhtmltopdf` is
missing. A successful Print Preview does not verify server PDF output.

## Install on an existing Bench site

Use a published revision of the candidate and test a restored copy of your
site first. Replace `YOUR_SITE` with the actual Bench site name. Record
the existing app commit and keep the site backup outside the app checkout.

```bash
cd /path/to/frappe-bench
bench version
bench --site YOUR_SITE list-apps
git -C apps/hamers_item_coding status --short
git -C apps/hamers_item_coding rev-parse HEAD
bench --site YOUR_SITE backup --with-files
```

If the app checkout has local edits, reconcile them before switching.
Fetch the published candidate and confirm that it contains the **actually
installed commit**. Stop if the ancestry check fails.

```bash
cd apps/hamers_item_coding
git fetch origin codex/eiva-cfo-main-upgrade
git merge-base --is-ancestor HEAD FETCH_HEAD
```

Only if the ancestry check succeeds, switch to the fetched commit and
run the upgrade.

```bash
git switch --detach FETCH_HEAD
cd ../..
bench --site YOUR_SITE migrate
bench build --app hamers_item_coding
bench restart
```

Open Item Coding and the three CFO reports. Use the site's current settings,
approved account mappings and finance permissions. A shared Bench serves
the same app checkout to every site. For Docker, build or select an image
containing the candidate commit and use the deployment's migration procedure.

To roll back, stop site traffic and workers, then restore the pre-upgrade
database and files with the recorded app revision and compatible framework
versions. Rebuild assets, restart the services and check the site. The restore
replaces any writes made since the backup. Plan the maintenance window
accordingly.
