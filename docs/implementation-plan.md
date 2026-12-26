# Implementation plan

## Current project

The merged Hamers Item Coding app targets Frappe and ERPNext v16.61.0.
The combined repository uses the Harness for development and keeps the generic overlay available for independent apps.
See [Hamers development](hamers-development.md) for the current setup and [testing](testing.md) for the verification gate.

## Eiva CFO Reporting component

Keep one installable Frappe app titled **Eiva Persian Frappe**, with package identity `hamers_item_coding`. Keep Item Coding in its current module. Put finance reports under `hamers_item_coding.eiva_cfo_reporting`. Use the existing Harness, `AGENTS.md`, feature tracker, CI and release process for both components.

Start with Trial Balance. Build an authorized ledger query and project posting-account balances onto explicit account levels. Report missing and ambiguous mappings separately. Add Account Ledgers, Balance Sheet and numbering adapters as separate features.

The first Desk report uses the **Eiva CFO Reporting Settings** switch, which defaults to off. Users need an approved finance role and full read access to the relevant ledger data. The report rejects row-restricted access pending coverage for every native source, including closing snapshots. Design any switch for Item Coding separately. Stopping issuance on an existing site must preserve prior codes, allocation history and protection for existing records.

Use the existing `hamers.localhost` site for read-only report verification. Use an approved account-level map for finance acceptance and the existing synthetic `QA-T01` transactions for technical comparison. See the [handoff](../session-handoff.md) for the site inventory and test results.

## Historical plan for the reusable foundation

### Scope and existing environment

Build a reusable Frappe development harness for an existing FM or native Bench environment.
The original foundation used FM 0.19.0 and Frappe 16.56.0 on version-16, with Python 3.14.2 and Node 24.11.0.
The initial manager shell command fails with a services-key error. A discovered Docker exec fallback is required.
Do not create another bench. The starter lives outside managed sites and has its own Git repository.
Keep application-specific findings in that application's plan, not in this starter.

### Architecture

Use project-local pinned skills, five harness subsystems and a portable overlay.
The original harness-creator generator supplies the artifact contract. Templates specialize it for Frappe.
Host scripts handle discovery, state, skills, templates and static checks.
FM containers or a native bench handle app scaffolding, installation, migration and real Frappe tests.
Keep bench and site names separate. Store local paths and runtime reports outside tracked configuration.

### Execution order

1. Inspect the manager, running services, mounted bench, installed version and native command options.
2. Create and install the first app with Bench. Back up before working-site mutation.
3. Inspect skill sources and pin their exact commits. Install local copies using the skills CLI.
4. Generate the harness and specialize instructions, feature state, verification and session handoff.
5. Build the reusable apply/bootstrap CLI and both environment adapters.
6. Test refusal paths, interrupted retries, clean-copy reuse and proper framework scaffolding.
7. Run real-site read-only checks and disposable-site tests. Record actual outcomes.
8. Review code and portability, remove temporary artifacts and document the acceptance results.

### Verification and acceptance

Fast checks cover syntax, shell syntax, Ruff, state, dependencies, skill integrity and upstream harness structure.
Integration mode reads a working site and checks real imports, installed hooks and module metadata.
Full mode requires an explicit marked disposable site, migration and real Bench test output.
A separate reuse test starts from a clean copy and applies the overlay to a differently named real scaffold.
Acceptance requires no overwritten user files, no core changes, no credentials and no business-app dependency.

### Risks and rollback

The prompt adapter currently supports Frappe 16. Stop on unsupported versions rather than guessing prompt order.
Manager mounts differ. Discover and validate them before executing. Do not assume bench name equals site name.
Backup and installation use native commands. Full mode never migrates the configured working site.
A failed bootstrap keeps the scaffold and explains the completed stage. Retry without overwriting changed files.
No reset, uninstall, database deletion, publishing or pushes are part of bootstrap.
