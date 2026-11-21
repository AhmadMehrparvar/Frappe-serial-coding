# Frappe Studio development

Use Studio for an approved custom product experience. Use Desk for conventional internal administration. Use conventional Vue only when the product needs a justified exception. This routing does not approve a design, business change, site mutation, or deployment.

The `studio-app-building` skill and this guide target the inspected Frappe 16.60.2 source at commit `2df0425571ebbaed878eabc3edc5b7e7c3327ae0`. The harness foundation was tested on Frappe 16.56.0. That test does not prove Studio support or runtime behavior. Check the installed Framework version and source before Studio work.

## Skill and responsibilities

Read `.agents/skills/studio-app-building/SKILL.md` for every Studio App or Studio Page task. Read RULES before changing bindings, events, or styles. Read DESIGN before building or restyling. Read ROUTING for routes, redirects, guards, or boot data. Read BUILT_IN_COMPONENTS before choosing components.

Use `frappe-app-dev` for Frappe APIs and test-site procedures. Use `frappe-code-review` for permissions, transactions, API boundaries, and security. Use `harness-creator` for harness changes. `ui-design` is optional. Do not apply Studio rules to ordinary Desk or Vue tasks.

## App types and source ownership

Check `Studio App.is_standard` before editing.

- A database-backed custom app stores page data in Studio documents and files in `Studio App File`. It is site-local and is not automatically versioned in the app repository.
- A standard app exports source under `<frappe_app>/studio/<studio_app>/`. Its app JSON, page JSON, scripts, components, and assets belong in Git. Standard edits require developer mode and an installed linked Frappe app.

Do not convert, export, or replace an existing app without explicit scope, a backup, and a rollback plan. For work that must ship between sites, use an approved standard app and review the exported source.

## Pages, blocks, and components

A Studio Page stores a block tree, resources, variables, and an optional page script. Keep its page ID stable. Prefer this order:

1. Reuse a suitable Frappe built-in component.
2. Compose layout from Studio containers and editable style values.
3. Create a reusable Studio Component when multiple pages share that part.
4. Use custom CSS only when block styles cannot express the rule, such as pseudo-elements or child selectors.
5. Use a custom Vue component only in a standard app when the built-ins and Studio Components cannot meet the need.

Prefer block style properties over CSS selectors tied to generated component IDs. Keep CSS scoped and findable in Studio source files. Custom database-backed apps do not support Tailwind classes. Standard apps support them through the installed build configuration. Do not add dependencies to database-backed apps.

## Data and backend boundaries

Read actual DocType fields before adding a resource. Keep bindings small. Put real computation in the page or component script. Use the owning Frappe app's API for business operations. The backend must enforce roles, document permissions, tenant scope, and input validation. A Studio page, route, hidden control, or resource filter does not grant authorization. Keep CSRF enabled. Do not move domain validation or secrets into page scripts.

## Editing, sync, preview, and build

For a standard app, start the Bench and run `bench --site <site> watch-studio` during local source iteration. The watcher discovers `studio/` folders at startup. Restart it after adding a folder. It imports changed source but does not sync deletions. Studio uses the Bench Vite server for preview. If the server is unavailable, follow the pinned skill's `yarn dev` instructions from `studio/frontend`.

Use `/dev/<app_route><page_route>` to review draft blocks. No published build is needed for preview. Publish only after review. On an authorized disposable site, build the published app with:

```sh
bench --site <site> build-studio-app <studio_app>
```

The command builds the published Studio app. It does not migrate the site. Do not run site-backed synchronization, publishing, or builds against a working site unless the task explicitly authorizes it.

## UX and acceptance

Follow the product's approved UI, language, calendar, and date rules. Where the product supports Persian, verify RTL and Persian date behavior. Check English LTR, responsive widths, keyboard access, accessible names, and light and dark themes where supported. Include meaningful loading, error, empty, and stale-data states. Keep school, tenant, and role context visible when the product needs them. Enforce every permission on the server.

Keep host-only harness checks independent of a running Frappe site. For Studio work, separate checks into:

1. Source structure: skill hash, JSON shape, block IDs, routes, resource references, and asset paths.
2. Real Studio sync: verify source appears in the intended Studio App on a marked disposable site.
3. Build: build the published page with the installed release.
4. Browser: inspect the actual route, console, network, keyboard, RTL, responsive layout, and themes.
5. Security: test allowed and denied roles, cross-school access, and guest access where enabled.

Site-backed checks require a verified disposable site. Mock remote mutations by default. Do not claim browser or Studio runtime verification from source checks or an HTTP status alone.

## Deployment and rollback

For standard apps, review the exported source and commit it before deployment. Build and test the same commit on a disposable site. Back up before production deployment and publish only with explicit authorization. Roll back by restoring the prior Git revision and rebuilding through the approved deployment path.

Database-backed custom apps are stored on one site. A successful local publish does not deploy their page data to another site. Record the current block tree and Studio App files before authorized changes. Use a site backup or a reviewed saved export for rollback. No generic cross-site deployment or rollback command is defined by this harness.

## Conflicts and boundaries

Preview and publishing behavior come from the pinned Frappe 16.60.2 skill and source. The harness still requires a build and rendered browser review for acceptance. Use preview during iteration and build at the authorized acceptance gate. Follow the installed release if its source differs, then update the skill pin and this guide through review.

This guide does not replace existing Desk workflows, approve business behavior, alter Education or LMS ownership, install another Frappe app, or authorize migration or production publishing.
