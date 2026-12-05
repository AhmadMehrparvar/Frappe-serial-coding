"""Read-only assertions executed with the site's real Frappe environment."""

import importlib
import json
import sys
from importlib.metadata import version
from pathlib import Path

import frappe

site, app, framework_version, erpnext_version = sys.argv[1:5]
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
	if framework_version and frappe.__version__ != framework_version:
		raise RuntimeError(f"Expected Frappe {framework_version}, got {frappe.__version__}")
	if not framework_version and frappe.__version__.split(".")[0] != "16":
		raise RuntimeError("The generic harness requires Frappe 16")
	versions = {"site": site, "app": app, "frappe": frappe.__version__, "app_version": version(app)}
	if erpnext_version:
		if "erpnext" not in frappe.get_installed_apps():
			raise RuntimeError("ERPNext is not installed on requested site")
		erpnext = importlib.import_module("erpnext")
		versions["erpnext"] = erpnext.__version__
		if versions["erpnext"] != erpnext_version:
			raise RuntimeError(f"Expected ERPNext {erpnext_version}, got {versions['erpnext']}")
	print(json.dumps(versions))

finally:
	if getattr(frappe.local, "db", None):
		frappe.db.rollback()
	frappe.destroy()
