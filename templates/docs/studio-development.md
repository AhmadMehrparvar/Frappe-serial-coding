# Frappe Studio development

Use Studio for an approved custom product experience. Use Desk for conventional internal administration. Use conventional Vue only when the product needs a justified exception. This routing does not approve a design, business change, site mutation, or deployment.

The `studio-app-building` skill and this guide target the inspected Frappe 16.60.2 source revision recorded in `skills.lock.json`. Check the installed Framework version and source before Studio work. The harness foundation's Frappe 16.56.0 test does not prove Studio support or runtime behavior.

## Required skill and app types

Read `.agents/skills/studio-app-building/SKILL.md` for every Studio App or Studio Page task. Read RULES before changing bindings, events, or styles. Read DESIGN before building or restyling. Read ROUTING for routes, redirects, guards, or boot data. Read BUILT_IN_COMPONENTS before choosing components.

Check `Studio App.is_standard` before editing. A database-backed custom app stores page data in Studio documents and files in `Studio App File`. It is site-local and is not automatically versioned in the app repository. A standard app exports source under `<frappe_app>/studio/<studio_app>/`; its JSON, scripts, components, and assets belong in Git. Standard edits require developer mode and an installed linked app. Do not convert or export an existing app without explicit scope, a backup, and a rollback plan.

## Blocks, data, and styling

A Studio Page stores a block tree, resources, variables, and an optional page script. Keep its page ID stable. Prefer Frappe built-ins, then editable Studio containers and styles, then shared Studio Components. Use custom CSS only when block styles cannot express the rule. Avoid selectors tied to generated component IDs. Custom database-backed apps do not support Tailwind classes or added dependencies. Use custom Vue components only in standard apps when Studio cannot meet the need.

Read DocType fields before adding resources. Keep bindings small and put real computation in scripts. Use the owning Frappe app's API for business operations. The backend must enforce roles, document permissions, tenant scope, and input validation. Routes, hidden controls, and resource filters do not grant authorization. Keep CSRF enabled. Do not put domain validation or secrets in page scripts.

## Sync, preview, build, and deploy

On a marked disposable site, use `bench --site <site> watch-studio` beside Bench during standard-app source iteration. The watcher discovers Studio folders at startup and does not sync deletions. Restart it after adding a folder. Preview drafts at `/dev/<app_route><page_route>`. Preview needs no build. Before acceptance, publish and run `bench --site <site> build-studio-app <studio_app>`, then inspect the real browser route.

Keep host-only checks independent from a running site. Separate source structure, real Studio synchronization, published build, browser review, and permission/cross-school negative checks. Site-backed checks require a verified disposable site. Check approved locales and dates, RTL where Persian is supported, responsive layout, keyboard access, themes, and loading/error/empty/stale states. Do not claim runtime verification from source checks or HTTP status alone.

For standard apps, commit the reviewed source and rebuild the prior Git revision for rollback. A database-backed app publish is site-local and does not deploy page data elsewhere. Record its block tree and Studio App files before authorized changes. Use a site backup or reviewed saved export to roll back. This harness defines no generic cross-site deployment command.

Follow the installed Frappe release when source differs, then update the skill pin and this guide through review. This guide does not authorize migration, production publishing, business changes, or changes to framework or integration ownership.
