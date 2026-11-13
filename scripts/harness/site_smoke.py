"""Read-only assertions executed with the site's real Frappe environment."""

import importlib
import json
import sys
from pathlib import Path

import frappe

site, app = sys.argv[1:3]
try:
	frappe.init(site=site)
	frappe.connect()
	if app not in frappe.get_installed_apps():
		raise RuntimeError("App is not installed on requested site")
	package = importlib.import_module(app)
	expected = Path.cwd().parent / "apps" / app / app
	if Path(package.__file__).resolve().parent != expected.resolve():
		raise RuntimeError("Imported app is outside the selected bench")
	hooks = importlib.import_module(app + ".hooks")
	if hooks.app_name != app or not hooks.app_title:
		raise RuntimeError("Invalid application hooks")
	if frappe.get_hooks("app_name", app_name=app) != [app]:
		raise RuntimeError("Frappe cannot resolve the app's hooks")
	if not frappe.db.exists("Module Def", {"app_name": app}):
		raise RuntimeError("No installed module metadata for app")
	if int(frappe.__version__.split(".")[0]) != 16:
		raise RuntimeError("This harness has been validated only on Frappe 16")
	print(
		json.dumps(
			{"site": site, "app": app, "frappe": frappe.__version__, "app_version": package.__version__}
		)
	)
finally:
	if getattr(frappe.local, "db", None):
		frappe.db.rollback()
	frappe.destroy()
