# Install and release Hamers Item Coding

## First-install demo scope

The Eiva CFO Reporting component is included in the existing
`hamers_item_coding` app. It adds three native Desk reports and its own
settings and mapping DocTypes. Finance reports default to disabled. An
administrator must configure account levels and explicitly enable the feature
before a finance user can open them. Item Coding remains in the same app.

This is suitable for a first installation and a guided demonstration on a
prepared ERPNext site. It is not a completed CFO acceptance release: the
cross-DocType global accounting voucher-number range is not implemented, and
the prior synthetic USD checks do not replace company-specific accounting
acceptance. Source-document series filters and the General Account number
ledger filter are available. The finance guide lists the current scope and
configuration. Do not describe D05/D06 as complete or use this build for
production financial sign-off.

For a new site, run the **Install on an existing ERPNext site** commands below.
If the site already has `hamers_item_coding`, follow **Upgrade an installed
site** instead; do not install a second copy or uninstall the existing app.
After migration, open **Eiva CFO Reporting Settings**, review the map records,
and enable reports only for the demonstration. Leave unreviewed account-level
rows unmapped and keep production voucher numbering unconfigured.

## Release status

Package version **1.2.0** is the release candidate. The user supplied an Excel
export of the current catalog on 2026-12-09. Its `11. Item Group` tab was
compared against `approved_prefixes.py` in this branch and local `main`:
family order and titles (37), leaf ownership, titles and prefixes (139), and
all 139 historical serial floors matched exactly. No catalog baseline change
was needed. The GitHub `main` comparison was against `8fd2ef9`.

The workbook's `14. Item` tab contains no item rows. Consequently the export
does not prove that a live ERPNext site's Items, HPI Code Allocations, and
Series values agree with the approved floors, nor can it identify specific
historical Item-code conflicts. Before enabling production issuance, an
authorized operator must reconcile those live records against the approved
floors with the workflow below. Do not issue production codes until that
reconciliation is clean.

The declared app dependency floor is Frappe 16.60.2 and ERPNext 16.60.0. The
user reports Frappe 16.60.2; the exact ERPNext patch installed on their site
is not yet known. The candidate was tested on the newest stable pair Frappe
16.65.0 / ERPNext 16.62.0. The two mapped-Variant errors found on the earlier
Frappe 16.60.2 / ERPNext 16.61.0 run were fixed in the app's native Variant
creation adapters. The latest pair now passes all 56 app integration tests.
Its exact tags and SHAs are below. The user's production Bench version must
still be checked with `bench version` before installation; no production site
was changed.

The latest stable tags Frappe v16.65.0
(`314dec450f578db4f4cd1987b152563648b32010`) and ERPNext v16.62.0
(`76df2a3f07707d8741862b28f2dfa18078763580`) were installed together and
tested after the adapter fix; framework upgrade/migration, asset build and all
56 app tests passed. Fresh app installation was separately tested on Frappe
16.64.0 / ERPNext 16.62.0. ERPNext v16.62.0 declares Frappe
`>=16.60.0,<17.0.0`. Earlier tests on Frappe 16.60.2 / ERPNext 16.61.0 and
16.56.0 / 16.55.0 were before the fix and are not evidence for the current app
on those pairs.

## Prerequisites

- A maintained, mutually compatible Frappe/ERPNext v16 Bench with Python 3.14
  and Node 24. The newest compatible stable pair above passed the complete app
  suite. Check the exact site versions and run the documented acceptance
  checks before production installation.
- An ERPNext site that has completed initial setup, with a database user able
  to install apps, migrate and build assets.
- Approved catalog data and an authorized System Manager for the reconciliation
  steps below.
- A verified site and files backup, and a tested restore procedure.

## Install on an existing ERPNext site

Run from the Bench directory. Replace `SITE` with the exact site name. Confirm
`bench version` and `bench --site SITE list-apps` before changing anything.

```sh
bench --site SITE backup --with-files
bench get-app --branch main https://github.com/AhmadMehrparvar/Frappe-serial-coding.git
bench --site SITE install-app hamers_item_coding
bench build --app hamers_item_coding
bench --site SITE migrate
bench --site SITE list-apps
```

Installation creates the app's configuration DocTypes and fields. It does not
mean the approved catalog is reconciled. Keep coding types pending or disabled
until the catalog and counters have been reviewed.

## Upgrade an installed site

Eiva Persian Frappe is the display name for the existing `hamers_item_coding`
app. If `bench --site SITE list-apps` lists `hamers_item_coding`, upgrade that
checkout in place. The same app owns the existing Item Coding DocTypes and
the new finance reports. Do not uninstall the app or run `install-app` again.

Schedule a maintenance window, stop background workers and web processes using
the Bench's normal service manager, then take a database and files backup.
Record the current app commit and Frappe/ERPNext versions. The Bench app is
linked from the repository root (the directory containing this `pyproject.toml`),
even though the importable Frappe package is `hamers_item_coding`. Set
`REPO_CHECKOUT` to that root checkout path and fetch the reviewed release from
main:

```sh
bench --site SITE backup --with-files
git -C "$REPO_CHECKOUT" fetch origin main
git -C "$REPO_CHECKOUT" checkout main
git -C "$REPO_CHECKOUT" pull --ff-only origin main
./env/bin/pip install -e "$REPO_CHECKOUT"
bench build --app hamers_item_coding
bench --site SITE migrate
bench version
bench --site SITE list-apps
```

Run the disposable-site acceptance checks for the exact framework pair before
upgrading a production site. Restart services and run a smoke check only after
migration succeeds.

## Reconcile the approved catalog before issuing codes

The approved current catalog export is the authority. Review family order, each six-digit prefix, parent/leaf
ownership, retired prefixes and historical serial floors against the ERPNext
Item Group tree, `HPI Catalog Prefix`, `HPI Item Coding Type`, `Series`, and
`HPI Code Allocation` records. Preserve prefixes as six-character text so
leading zeros survive. Record every discrepancy and resolve it from approved
evidence; never infer a missing owner or floor from the code sequence.

1. Back up and import the approved family and leaf tree through ERPNext Item
   Group Data Import. Verify parent/child order and that every coded leaf has
   the exact approved name and parent.
2. In Desk, open **HPI Catalog Baseline Import** and use Data Import to stage
   the approved baseline rows. Provide prefix, approved parent and leaf,
   historical floor, retired status and approval evidence. Save, preview each
   row, and resolve rejected conflicts from the approved source before retry.
   Apply only reviewed rows. The preview checks current ownership, allocations,
   counters, and protected floors; it rejects reassignment, reactivation of a
   retired prefix, and floor reductions.
3. Create or import coding types only for approved active leaves. Reconcile
   each type against the approved baseline and observed Item/Allocation/Series
   history. Confirm the effective serial floor is at least the approved floor
   and the greatest existing reservation. Do not mark a type complete or
   enable issuance while any ownership or floor conflict remains.
4. Have a second authorized reviewer check the row audit snapshots and
   representative allocated codes. Only then may an operator enable routine
   issuance for that reconciled prefix.

For this checked workbook, the source columns are `item_group_name`,
`parent_item_group`, `is_group`, family/leaf code, `آخرین سریال تخصیص‌یافته`,
and `پیشوند FFFSSS`. Keep code columns as text. The app's baseline importer
expects one staged row with `prefix`, `expected_parent`, `expected_leaf`,
`historical_floor`, `retired`, and approval `evidence`; map the workbook's last
allocated serial to the floor only after verifying it is the approved floor.
The importer deliberately previews and applies each row separately. Technical
definitions use **HPI Specification Import** per coding type; it supports
adding/changing/retiring definitions with `attribute_key`, label, type, unit,
required flag, choices, native attribute mapping and approved meaning key.
The workbook lists 332 suggested specifications across the same 139 leaves,
but importing them is a separate reviewed configuration task. The Sheet tab is
not auto-applied to ERPNext by install or migrate.

## Backup and rollback

Keep the database backup and both public and private files backups outside the
Bench until the upgraded site passes acceptance. Bench creates separate
database, public-files and private-files archives; check their exact names and
copy them together to the protected backup location. If migration or smoke
checks fail, stop the site's processes and restore all three from the same
backup set:

```sh
bench --site SITE restore /backup/SITE/database.sql.gz \
  --with-public-files /backup/SITE/files.tar \
  --with-private-files /backup/SITE/private-files.tar \
  --db-root-username root --db-root-password DB_ROOT_PASSWORD
```

Replace paths with the actual backup filenames and supply the DB root password
through the site's approved secret mechanism. Restore the app checkout to its
recorded commit. Do not try to roll back a schema migration by merely checking
out older code. Verify the restored site and record the incident before
reopening it.

Production installation, migration, catalog changes and code issuance are not
part of this release preparation.
