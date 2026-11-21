# Frappe agent harness maintainer instructions

This repository builds a reusable development harness. It does not contain a Frappe app.

## Startup Workflow

- Read docs/implementation-plan.md, progress.md, session-handoff.md and feature_list.json.
Inspect Git status and preserve existing edits. Run ./init.sh.
Read local code-style, technical-writing and harness-creator skills for harness changes.
Read frappe-app-dev and frappe-code-review before changing framework adapters or app templates.
Use FM/Bench instead of the upstream app-dev skill's Pilot commands. See docs/frappe-manager.md.

## Frontend and Studio routing

Use Desk for conventional internal administration, Studio for approved custom product experiences, and conventional Vue only for justified exceptions. This routing does not approve a product or site change. Studio work requires `.agents/skills/studio-app-building/SKILL.md`; read its RULES, DESIGN, ROUTING and BUILT_IN_COMPONENTS references as relevant. Do not apply Studio instructions to ordinary Desk or Vue work. See `docs/studio-development.md`.

## Scope: one feature at a time

Keep one feature in_progress. Honor dependencies. Do not add business-specific names to generic templates.
Keep templates app-independent. Generate Python packages through Bench, never by renaming an existing package.
Never alter core, bypass permissions, dump site credentials or run mutation tests against a working site.
Do not delete existing sites, databases or apps. Bootstrap must refuse conflicting files.

## Verification Commands

- ./scripts/verify.sh fast (syntax, Ruff lint/format, state, skills and upstream structural validation)
- python3 -B -m unittest discover -s tests -v (safe reuse, idempotency and failure gates)
- ./scripts/test-reuse.sh --scaffold-root PATH (independent, real Bench-scaffolded app)

## Definition of Done

Acceptance criteria pass with actual command and output evidence. Never claim app tests from structural checks.
Set status to verified only with evidence. Preserve blocked and pending work without deleting criteria.
Use frappe-code-review to review the permission, transaction and filesystem boundaries.
Audit and ship-it skills run only by explicit invocation. No remote publishing is part of this task.

## End of Session

Update progress.md, session-handoff.md and feature_list.json. Record blockers and exact next action.
Inspect diff and Git status. Leave a clean, restartable repository. Commit only when the user authorizes it.
