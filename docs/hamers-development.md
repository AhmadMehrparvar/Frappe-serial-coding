# Develop Hamers Item Coding

Use the tracked app and the existing Bench discovery, skill verification, and session state.
Read the [operator guide](operator-guide.fa.md) for phase one behavior.
Phase two integrated the source and Harness into `main` through [PR #1](https://github.com/AhmadMehrparvar/Frappe-serial-coding/pull/1) at `de31acb`.

## Select a stable v16 baseline

Check the official [Frappe releases](https://github.com/frappe/frappe/releases) and [ERPNext releases](https://github.com/frappe/erpnext/releases) independently. Select the newest compatible published stable tags in major version 16. Exclude drafts, prereleases, and branch heads. Check the release notes and tagged dependency metadata against the app's package requirements. Record the date, exact tags, resolved commit SHAs, and actual Bench versions in the handoff. Run the acceptance tests on a matching disposable site.

The [Sprint 1 baseline](hamers-sprint1-baseline.md) traces the selected releases and reference behavior. The tracked Harness integration settings below pin the original integration check. Use the handoff commands for a separately pinned sprint Bench.

## Bench and site

1. Select an existing Bench with a mutually compatible stable Frappe/ERPNext v16 pair. The app package constraints are Frappe `>=16.60.2,<17.0.0` and ERPNext `>=16.60.0,<17.0.0`. The release guide records the exact pair tested for this candidate and the limits of older-pair evidence.
2. From Bench, link this checkout using `bench get-app --soft-link /absolute/path/to/Frappe-serial-coding --skip-assets`.
3. On a disposable site, install ERPNext first. Install `hamers_item_coding` next and complete standard ERPNext setup to load Item Groups and UOMs.
4. Set `FRAPPE_BENCH` to the native Bench path. If your working site differs from `hamers.localhost`, set `site_name` in the ignored `.harness/local.json`. The FM adapter accepts `manager`, `bench_name`, and `site_name` there.

If Bench already links another app checkout with the same package name, use a separate Bench for this checkout.
Use the app's normal Bench build and migration commands when needed.
The generic bootstrap and overlay remain available for independent apps.

## Prepare the manual verification gate

```bash
./scripts/verify.sh integration
# From Bench, on the separate disposable site:
bench --site test_hamers_integration set-config -p allow_tests True
printf '%s\n' '{"app":"hamers_item_coding","disposable":true}' \
  > sites/test_hamers_integration/.agent-harness-disposable.json
# From this repository:
./scripts/verify.sh full --test-site test_hamers_integration --allow-test-site-mutations
```

See [testing](testing.md) for what each check covers and when to run it.

## Correct an Item Group title

Open the existing family or leaf in Desk and select **Correct Title**. Enter the new title text and the reason. The action keeps the numeric prefix and opens the corrected Item Group.

The operator needs **System Manager** and write access to the Item Group, such as **Item Manager**. The action changes the native group name with Frappe's rename API. It keeps the tree, Item Codes, and Series counters. Standard rename, merge, and structural edits remain guarded.

The action updates the live catalog baseline and records the actor, reason, and old and new names in **HPI Group Title Correction**. It updates a leaf's coding-type label when that label matched the previous leaf title. Existing allocation data and legacy JSON stay intact. Historical imports use audited prior names to validate the original payload hash. Refresh a staged import preview after a title correction.

The POST request commits the rename, live baseline updates, and audit together. If a lock conflict interrupts the request, reload the group and try again from its current name.

## Move a managed Item

Open the saved Item in Desk and select **Move to Item Group**. The operator needs **System Manager**, write access to the Item, and read access to both catalog assignments. Choose the destination leaf and select **Preview Move**.

Review the destination family, prefix, inherited defaults, and required specifications. A preview holds no serial and expires after 15 minutes. Confirm the mapped values, enter a reason, and review external references before moving. Pause integrations and scripts that write the old code during the change.

Set the same **Approved Meaning Key** on two specification definitions only
when their meaning is approved as equivalent. Keys are configured in ERPNext
and can be staged through HPI Specification Import using `meaning_key` in the
changes JSON. Preview carries a value only when the meaning key is present on
both definitions and the type, unit and applicable choice value agree. Labels
and specification keys alone do not establish equivalence. Review the displayed
source values and every destination value; unspecified meanings start blank.
The move audit preserves both source and confirmed destination specifications.
For a coding type already in use, propose meaning-key changes through
**Synchronize Item Specifications** or specification staging and review the
reported before and after keys before applying. Older move audits do not have a
destination snapshot. API callers must submit an entry for every destination
specification, including an empty string for an intentionally blank value.

The first release supports standalone non-stock Items. Resolve any stock history, serial or batch tracking, sales and purchase references, manufacturing dependencies, or variant relationships before using the action. A zero balance does not clear a Bin or stock history dependency. The action can carry comments, file attachments, and earlier move audit links through the native rename. External systems and custom text references need an operator review.

After success, Desk opens the same Item under its destination code. The original issue stays in **HPI Code Allocation**, and **HPI Item Move** records the old and new codes, groups, actor, reason, and source specifications. Retrying the same confirmation returns the recorded result.

The latest end-to-end acceptance evidence, version pair, and unsupported dependency limits are in the [Sprint 4 acceptance record](hamers-sprint4-acceptance.md).

## Align a Variant specification (work in progress)

In a coding type, set **Native Item Attribute** only when the native attribute
and Hamers specification represent the same property and use compatible
values. No association is inferred from names. For a type already used by
Items, propose the change with **Synchronize Item Specifications**, or stage
an HPI Specification Import Change whose `changes` JSON contains
`{"native_attribute":"Item Attribute name"}`. Preview identifies inconsistent
Variants and blocks applying the mapping until they are resolved. The preview
does not alter Items. Review the native value and specification value against
the original source before resolving a conflict.

To explicitly accept the native value for a reviewed Variant, use **Resolve
Variant Specification** on the coding type. Enter the Item, specification
key, native attribute, both reviewed values and a reason. The action checks
that the values have not changed, uses a normal Item save, and adds an Item
comment containing the old and new values and reason. If the native value is
incorrect or missing, correct the underlying data through the supported
ERPNext workflow first. Refresh the migration preview before applying it.
This workflow is under acceptance testing; do not deploy it yet.

### Attribute value changes and signature repair (work in progress)

An Item Attribute value edit checks mapped specifications and recalculates
signatures of affected coded Variants in the same request. Conflicts reject the
edit; correct the underlying Item values explicitly before retrying. The
current implementation blocks operations involving more than 500 coded
Variants. In one disposable-site observation, updating 500 Variants took
8.842 seconds and 501 were rejected. This is not a production benchmark.

System Managers can call the POST methods
`hamers_item_coding.variant_signatures.diagnostic` with `attribute`, then
`hamers_item_coding.variant_signatures.repair` with the same `attribute` and
the returned `revision`. The diagnostic is read-only; repair refuses a stale
revision or any mapping or duplicate conflict. Review and resolve conflicts
before trying again.

ERPNext 16.62.0 rebuilds Item Names on an abbreviation rename only when an
Item Code matches its prior generated Variant Code. For Hamers numeric codes
that comparison normally fails, so the name remains as it was. Review names
manually after an abbreviation change; do not automatically replace custom
names. See the installed [ERPNext source](https://github.com/frappe/erpnext/blob/v16.62.0/erpnext/controllers/item_variant.py).

## Catalog and transaction rules

### Import approved prefix baselines

A System Manager with import permission can use Data Import to create rows in
**HPI Catalog Baseline Import**. Enter each six-digit prefix as text, the
approved parent and leaf names, historical floor, retired flag and approval
evidence. Save each row and select **Preview Baseline**; review the current and
proposed values and counter before applying. Each row is applied separately.
Rejected rows can be corrected and previewed again; applied rows remain as an
audit record with the actor, evidence and before/after snapshot.

An active prefix requires an existing leaf under the specified parent. Existing
ownership and retired prefixes cannot be reassigned or reactivated by this
workflow, and protected floors cannot be lowered. A retired prefix without
ownership can be reserved with both group names blank. Applying a higher floor
to a completed coding type reconciles its counter, and retiring a type disables
new issuance. Review conflicting or missing allocation ownership before retrying;
historical group-title differences require separate reconciliation. An existing
baseline or counter change invalidates an earlier preview. Use only approved
catalog data; this workflow does not read or modify the live Sheet.

Use the [approved Google Sheet](https://docs.google.com/spreadsheets/d/1RY4jyjiP1445aa7v7fSPUeHFEpEZqw-rnDo9krVpnmA/edit) for catalog decisions. Check it again before changing catalog data.
Use ERPNext records for routine changes. Preserve existing Item identifiers, permissions, and per-prefix counters.
Use the tagged [Frappe database](https://github.com/frappe/frappe/blob/v16.61.0/frappe/database/database.py), [Data Import](https://github.com/frappe/frappe/blob/v16.61.0/frappe/core/doctype/data_import/importer.py), and [ERPNext Item](https://github.com/frappe/erpnext/tree/v16.61.0/erpnext/stock/doctype/item) source.

The static guard rejects application commits and full rollbacks. It permits the named rollbacks in the failed-insert, failed-title-correction, and failed-move tests.
Two existing app import workflows may roll back to their own named savepoints to reject failed work within the transaction.
The allocation writer and catalog seed patch may insert their internal records with explicit permission bypass.
Each exception is scoped to its exact file and function.

The source app and its Git history come from `832ba87787bd21b6d24348418eb5f529a919249f`.
The original skill pins and third-party notices stay in the repository. No vendor trees were added.

## Integration evidence, 2026-12-05

- `./init.sh` and fast checks passed. The structural validator scored 100/100.
- `python3 -B -m unittest discover -s tests -v` passed 13 host tests.
- `./scripts/verify.sh integration` passed using the linked combined repository.
- `./scripts/verify.sh full --test-site test_hamers_integration --allow-test-site-mutations` migrated a separate MariaDB site and passed 28 app tests.
- Both runtime checks reported Frappe 16.61.0, ERPNext 16.61.0, and Hamers Item Coding 1.1.0.

The phase one performance comparison used synthetic records and in-process timing. HTTP and production-size performance were outside this integration run.
The FM and Studio workflows remain available for other tasks. This run used native Bench.
