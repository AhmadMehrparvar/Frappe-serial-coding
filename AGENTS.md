# Frappe agent harness maintainer instructions

This repository builds a reusable development harness. It does not contain a Frappe app.

## Startup Workflow

- Read `docs/implementation-plan.md`, `progress.md`, `session-handoff.md`, and `feature_list.json`.
- Inspect Git status and recent history. Preserve existing edits, then run `./init.sh`.
- Read the local `code-style`, `technical-writing`, and `harness-creator` skills for harness changes.
- Read `frappe-app-dev` and `frappe-code-review` before changing framework adapters or app templates.
- Use FM/Bench instead of upstream Pilot commands. See `docs/frappe-manager.md`.

## Scope: One feature at a time

- Keep one feature `in_progress` and honor its dependencies.
- Keep templates app-independent. Generate Python packages through Bench; never rename an existing package.
- Never edit core, bypass permissions, expose credentials, or run mutation tests on a working site.
- Bootstrap must refuse conflicting files. Never delete existing sites, databases, or apps.
- Use Desk for internal administration, Studio for approved product experiences, and Vue only for justified exceptions.
- Read `.agents/skills/studio-app-building/SKILL.md` for Studio work. Do not apply it to Desk or Vue work.

## Git workflow

- Create a local Conventional Commit for each completed feature, bug fix, and logical change.
- Local commits are pre-authorized. Do not ask for commit approval.
- Review the staged diff and run focused checks before each commit. Keep unrelated user changes out.
- Never push, rewrite history, or use destructive Git operations.

## Verification

- `./scripts/verify.sh fast` checks syntax, lint, formatting, state, skills, and harness structure.
- `python3 -B -m unittest discover -s tests -v` checks safe reuse, idempotency, and failure gates.
- `./scripts/test-reuse.sh --scaffold-root PATH` checks reuse with an independent Bench scaffold.
- Run only checks relevant to the change. Never claim app tests from structural checks.
- Mark a feature `verified` only with acceptance evidence. Preserve pending and blocked criteria.
- Use `frappe-code-review` for permission, transaction, and filesystem boundaries.
- Run audit and ship-it skills only when explicitly invoked. No remote publishing is part of harness work.

## Definition of Done

- A feature is done only when its acceptance criteria pass and evidence is recorded.

## End of Session

- Update `progress.md`, `session-handoff.md`, and `feature_list.json` with evidence, blockers, and next steps.
- Commit completed agent-owned changes. Inspect the final diff and leave a clean restart path.
