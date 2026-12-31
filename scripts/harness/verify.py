"""Static, read-only integration, and guarded disposable-site validation."""

import argparse
import ast
import os
import re
import shutil
import sys

from common import ROOT, load, project, run, save
from environment import Environment
from skills import check as check_skills
from state import check as check_state


def main():
	parser = argparse.ArgumentParser(description=__doc__)
	parser.add_argument("mode", choices=["fast", "integration", "full"], nargs="?", default="fast")
	parser.add_argument("--test-site")
	parser.add_argument("--allow-test-site-mutations", action="store_true")
	args = parser.parse_args()
	report = ROOT / f".harness/reports/{args.mode}.json"
	if report.exists():
		report.unlink()
	if args.mode in {"fast", "full"}:
		fast()
	if args.mode in {"integration", "full"}:
		config = project()
		environment = Environment(config)
		if config.get("framework_version"):
			linked = environment.host_bench / "apps" / config["app_name"]
			if linked.resolve() != ROOT:
				raise ValueError("Link this repository into the selected Bench before verifying it")
		integration(environment, config["site_name"], config)
		if args.mode == "full":
			full(environment, config, args)
	save(ROOT / f".harness/reports/{args.mode}.json", {"status": "PASS", "mode": args.mode})
	print(f"PASS: {args.mode}")


def fast():
	check_state()
	check_skills()
	for file in ROOT.glob("scripts/**/*.py"):
		ast.parse(file.read_text(), filename=str(file))
	for file in [ROOT / "init.sh", *ROOT.glob("scripts/*.sh")]:
		run(["bash", "-n", str(file)])
	config_file = ROOT / ".harness/project.json"
	if config_file.exists():
		config = load(config_file)
		app = ROOT / config["app_name"]
		for relative in ["__init__.py", "hooks.py", "patches.txt", "modules.txt"]:
			if not (app / relative).is_file():
				raise ValueError(f"Missing scaffold file: {relative}")
		for file in app.rglob("*.py"):
			ast.parse(file.read_text(), filename=str(file))
		security(app)
		if not (ROOT / "pyproject.toml").is_file():
			raise ValueError("Missing Frappe package metadata")
	for relative in ["AGENTS.md", "progress.md", "session-handoff.md", "docs/implementation-plan.md"]:
		if not (ROOT / relative).is_file():
			raise ValueError(f"Missing harness artifact: {relative}")
	for path in ROOT.rglob("*"):
		if any(part in {".git", ".venv", "node_modules", "__pycache__"} for part in path.parts):
			continue
		if path.is_symlink() and not path.exists():
			raise ValueError(f"Broken symlink: {path}")
	ruff = os.environ.get("RUFF_BIN") or shutil.which("ruff")
	if not ruff:
		raise ValueError("Ruff is required. Install requirements-dev.txt into a virtual environment.")
	for arguments in [["check"], ["format", "--check"]]:
		targets = (
			[ROOT / "scripts", ROOT / "tests"]
			if config_file.exists() and config.get("framework_version")
			else [ROOT]
		)
		run([ruff, *arguments, "--config", str(ROOT / "ruff.toml"), *map(str, targets)])
	run(
		[
			"node",
			str(ROOT / ".agents/skills/harness-creator/scripts/validate-harness.mjs"),
			"--target",
			str(ROOT),
		]
	)


def security(app):
	patterns = [
		r"allow_guest\s*=\s*True",
		r"frappe\.db\.commit\s*\(",
		r"frappe\.db\.sql\s*\(",
		r"\b(eval|exec)\s*\(",
	]
	for file in app.rglob("*.py"):
		# Ignore scaffold comments, scan active code for review-required mechanisms.
		tree = ast.parse(file.read_text())
		code = ast.unparse(tree)
		if any(re.search(pattern, code) for pattern in patterns) or has_unreviewed_call(app, file, tree):
			raise ValueError(f"Security-sensitive pattern requires review and a scoped policy change: {file}")
	print("PASS: app security pattern checks (not a complete security audit)")


def has_unreviewed_call(app, file, tree):
	rollbacks = {
		(
			"eiva_cfo_reporting/test_company_balance_sheet.py",
			"test_company_closing_baseline_against_native",
		): "eiva_company_closing_baseline",
		(
			"eiva_cfo_reporting/test_company_balance_sheet.py",
			"test_configured_balance_and_fail_closed_paths",
		): "eiva_company_profile",
		(
			"eiva_cfo_reporting/test_s08_permissions.py",
			"test_finance_and_restriction_boundaries",
		): "s08_roles",
		(
			"eiva_cfo_reporting/test_s06_two_sided.py",
			"test_native_profit_bridge_and_coverage",
		): "s06_two_sided",
		(
			"eiva_cfo_reporting/test_s05_formula_integration.py",
			"test_native_formula_inclusion",
		): "s05_formula",
		(
			"eiva_cfo_reporting/test_s04_coverage_integration.py",
			"test_native_coverage_and_balance_cases",
		): "s04_coverage",
		(
			"eiva_cfo_reporting/test_s03_integration.py",
			"test_annual_comparison_against_native",
		): "s03_fiscal_comparison",
		("test_item_coding.py", "test_late_insert_failure_rolls_back_the_series"): "failed_item_insert",
		(
			"test_item_coding.py",
			"test_group_title_correction_rolls_back_after_native_rename",
		): "failed_group_title",
		(
			"test_item_coding.py",
			"test_move_rolls_back_after_allocation_and_native_rename",
		): "failed_item_move",
		("historical_import.py", "process"): "hpi_historical_row",
		("specification_import.py", "apply"): "hpi_specification_import",
	}
	internal_inserts = {
		("allocation.py", "insert_allocation"),
		("patches/v1_2/store_catalog_configuration.py", "insert_baseline"),
	}
	relative = file.relative_to(app).as_posix()
	reviewed = set()
	if app.name == "hamers_item_coding":
		for function in ast.walk(tree):
			if not isinstance(function, ast.FunctionDef):
				continue
			scope = (relative, function.name)
			calls = [node for node in ast.walk(function) if isinstance(node, ast.Call)]
			savepoint = rollbacks.get(scope)
			for call in calls:
				if (
					savepoint
					and ast.unparse(call) == f"frappe.db.rollback(save_point={savepoint!r})"
					and any(
						earlier.lineno < call.lineno
						and ast.unparse(earlier) == f"frappe.db.savepoint({savepoint!r})"
						for earlier in calls
					)
				):
					reviewed.add(call)
				if scope in internal_inserts and ast.unparse(call.func).endswith(".insert"):
					reviewed.add(call)
	for call in ast.walk(tree):
		if not isinstance(call, ast.Call) or call in reviewed:
			continue
		if ast.unparse(call.func) == "frappe.db.rollback":
			return True
		if any(
			keyword.arg == "ignore_permissions" and ast.unparse(keyword.value) == "True"
			for keyword in call.keywords
		):
			return True
	return False


def integration(environment, site, config):
	code = (ROOT / "scripts/harness/site_smoke.py").read_text()
	environment.python(
		code,
		[
			site,
			config["app_name"],
			config.get("framework_version", ""),
			config.get("erpnext_version", ""),
		],
	)


def full(environment, config, args):
	site = args.test_site
	if not args.allow_test_site_mutations or not site or site == config["site_name"]:
		raise ValueError("Full requires a separate --test-site and --allow-test-site-mutations")
	if not re.fullmatch(r"test_[a-z0-9_]+", site):
		raise ValueError(
			"Disposable test site names must start with test_ and use letters, digits, underscores"
		)
	marker = environment.host_bench / "sites" / site / ".agent-harness-disposable.json"
	if not marker.is_file() or load(marker) != {"app": config["app_name"], "disposable": True}:
		raise ValueError("Disposable marker missing or mismatched. See docs/testing.md.")
	working_config = environment.host_bench / "sites" / config["site_name"] / "site_config.json"
	test_config = marker.parent / "site_config.json"
	if not test_config.is_file() or test_config.resolve() == working_config.resolve():
		raise ValueError("The disposable site must have its own site configuration")
	if load(test_config).get("db_name") == load(working_config).get("db_name"):
		raise ValueError("The disposable site must use a separate database")
	integration(environment, site, config)
	environment.site(site, "migrate")
	selection = (
		["--module", config["test_module"]] if config.get("test_module") else ["--app", config["app_name"]]
	)
	result = environment.site(site, "run-tests", *selection, capture=True)
	output = result.stdout + result.stderr
	print(output)
	if not re.search(r"Ran [1-9][0-9]* tests?", output) or not re.search(r"(?m)^OK(?:\s|$)", output):
		raise ValueError("Bench returned without evidence of successful test execution")


if __name__ == "__main__":
	try:
		main()
	except (ValueError, OSError) as error:
		print(f"FAIL: {error}", file=sys.stderr)
		raise SystemExit(1) from error
