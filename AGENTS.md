# Hamers Item Coding development instructions

This repository develops Hamers Item Coding on Frappe and ERPNext v16. Use the development guide for release selection.

## Startup Workflow

- Read `docs/hamers-development.md`, `docs/implementation-plan.md`, `progress.md`, and `session-handoff.md`.
- Check `feature_list.json` for current acceptance status.
- Inspect Git status and recent history. Preserve existing edits, then run `./init.sh`.
- Use `harness-creator` for Harness structure, verification, or session state. Use `technical-writing` for guides and handoffs.
- Use `code-style` when writing code. Use `frappe-app-dev` for Hamers app code, Frappe APIs, migrations, or site tests.
- Use `frappe-code-review` for changes to permissions, transactions, filesystem access, or framework adapters.
- Use FM/Bench instead of upstream Pilot commands. See `docs/frappe-manager.md`.

## Scope: One feature at a time

- Keep one feature `in_progress` and honor its dependencies.
- Preserve the `hamers_item_coding` package, Bench identity, and existing DocTypes and APIs.
- The Google Sheet linked in the development guide is the authority for approved catalog data. Reopen it before catalog changes.
- Keep groups, choices, and coding configuration in ERPNext. Preserve leading zeros, allocation history, permissions, and row locks.
- Keep generic overlays independent of the installed app.
- Never edit core, bypass permissions, expose credentials, or run mutation tests on a working site.
- Bootstrap must refuse conflicting files. Never delete existing sites, databases, or apps.
- Use Desk for internal administration, Studio for approved product experiences, and Vue only for justified exceptions.
- Read `.agents/skills/studio-app-building/SKILL.md` for Studio work. Do not apply it to Desk or Vue work.

## Git workflow

- Create a local Conventional Commit for each completed feature, bug fix, and logical change.
- Local commits are pre-authorized. Do not ask for commit approval.
- Review the staged diff and run focused checks before each commit. Keep unrelated user changes out.
- Publish review branches when requested. Use the normal PR review and merge policy. Preserve Git history.

## Verification

- Run `./scripts/verify.sh fast` for static checks. Run `python3 -B -m unittest discover -s tests -v` for Harness changes.
- For app behavior changes, run the manual integration and disposable-site checks in [docs/testing.md](docs/testing.md).
- For overlay changes, use `./scripts/test-reuse.sh --scaffold-root PATH` when an independent Bench scaffold is available.
- If a check cannot run, report its command and missing prerequisite. Keep its status unverified.
- Mark a feature `verified` only with acceptance evidence. Preserve pending and blocked criteria.
- Run audit and ship-it skills only when explicitly invoked.

## Definition of Done

- A feature is done only when its acceptance criteria pass and evidence is recorded.

## End of Session

- Update `progress.md`, `session-handoff.md`, and `feature_list.json` with evidence, blockers, and next steps.
- Commit completed agent-owned changes. Inspect the final diff and leave a clean restart path.
