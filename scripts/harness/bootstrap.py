"""Create and install an app in an existing bench, then apply the generic harness."""

import argparse
import ast
import keyword
import re
import sys

from apply import apply
from common import format_scaffold, formatter, run, save
from environment import Environment


def main():
	parser = argparse.ArgumentParser(description=__doc__)
	parser.add_argument("--app-name", required=True)
	parser.add_argument("--app-title", required=True)
	parser.add_argument("--bench-name", required=True)
	parser.add_argument("--site-name", required=True)
	parser.add_argument("--manager", choices=["fm", "bench"], default="fm")
	parser.add_argument("--bench-path", help="Required for a native Bench")
	parser.add_argument(
		"--dry-run", action="store_true", help="Discover and show actions without changing the bench"
	)
	args = parser.parse_args()
	validate(args)
	formatter()
	config = {
		key: getattr(args, key) for key in ["app_name", "app_title", "bench_name", "site_name", "manager"]
	}
	if args.bench_path:
		config["bench_path"] = args.bench_path
	environment = Environment(config)
	version = environment.python("import frappe; print(frappe.__version__)", capture=True).stdout.strip()
	if not version.startswith("16."):
		raise ValueError(f"Scaffold prompt adapter is validated for Frappe 16 only. Found {version}")
	target = environment.host_bench / "apps" / args.app_name
	print(f"Frappe {version}. Target: {target}. Site: {args.site_name}.")
	if target.exists():
		validate_existing(target, args)
	if args.dry_run:
		print(
			"DRY RUN: scaffold if absent, backup, install if absent, "
			"apply overlay, verify skills, fast + integration."
		)
		return
	lock = environment.host_bench / (".agent-harness-" + args.app_name + ".lock")
	try:
		lock.mkdir()
	except FileExistsError as error:
		raise ValueError(
			f"Bootstrap is already running or interrupted. Inspect then remove empty lock: {lock}"
		) from error
	try:
		if not target.exists():
			scaffold(environment, args)
			format_scaffold(target, args.app_name)
		validate_existing(target, args)
		registered = (environment.host_bench / "sites/apps.txt").read_text().splitlines()
		if args.app_name not in registered:
			raise ValueError(
				"Scaffold exists but Bench installation was interrupted. Repair with Bench before retrying."
			)
		installed = environment.python(
			"import frappe, sys, json; frappe.init(site=sys.argv[1]); frappe.connect(); "
			"print(json.dumps(frappe.get_installed_apps())); frappe.db.rollback(); frappe.destroy()",
			[args.site_name],
			capture=True,
		).stdout
		import json

		if args.app_name not in json.loads(installed):
			environment.site(args.site_name, "backup")
			environment.site(args.site_name, "install-app", args.app_name)
		# No implicit working-site migration. App installation performs initial schema synchronization.
		portable = {key: value for key, value in config.items() if key != "bench_path"}
		apply(target, portable)
		if args.manager == "bench":
			save(target / ".harness/local.json", {"bench_path": str(environment.host_bench)})
		run([str(target / "scripts/setup-skills.sh")])
		run([str(target / "scripts/verify.sh"), "fast"])
		run([str(target / "scripts/verify.sh"), "integration"])
		print(f"READY: {target}. Read AGENTS.md and run ./init.sh.")
	finally:
		lock.rmdir()


def validate(args):
	if not re.fullmatch(r"[a-z][a-z0-9_]{1,63}", args.app_name) or keyword.iskeyword(args.app_name):
		raise ValueError("app-name must be a Python snake_case identifier, 2-64 characters")
	if args.app_name in {"frappe", "erpnext", "bench"}:
		raise ValueError("Reserved app name")
	if not re.fullmatch(r"[A-Za-z][A-Za-z0-9 _-]{1,99}", args.app_title):
		raise ValueError("app-title must be 2-100 plain letters, digits, spaces, underscores or hyphens")
	for name in [args.bench_name, args.site_name]:
		if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}", name) or ".." in name:
			raise ValueError("Invalid bench/site name")
	if args.manager == "bench" and not args.bench_path:
		raise ValueError("--bench-path is required for manager bench")


def validate_existing(target, args):
	hooks = target / args.app_name / "hooks.py"
	if not hooks.is_file() or not (target / "pyproject.toml").is_file():
		raise ValueError("Existing app directory is incomplete. Refusing overwrite.")
	metadata = {}
	for node in ast.parse(hooks.read_text()).body:
		if isinstance(node, ast.Assign) and isinstance(node.value, ast.Constant):
			for assignment in node.targets:
				if isinstance(assignment, ast.Name):
					metadata[assignment.id] = node.value.value
	if metadata.get("app_name") != args.app_name or metadata.get("app_title") != args.app_title:
		raise ValueError("Existing app identity does not match requested name/title")


def scaffold(environment, args):
	help_text = environment.execute(["bench", "new-app", "--help"], capture=True).stdout
	if "APP_NAME" not in help_text:
		raise ValueError("Unsupported Bench new-app command")
	branch = environment.execute(
		["git", "-C", "apps/frappe", "branch", "--show-current"],
		capture=True,
	).stdout.strip()
	if not branch:
		raise ValueError("Frappe is detached. Choose a branch before using the prompt adapter")
	answers = [
		args.app_title,
		"Standalone Frappe application",
		"Development Team",
		"dev@example.invalid",
		"mit",
		"n",
		branch,
	]
	environment.execute(["bench", "new-app", args.app_name], input="\n".join(answers) + "\n")


if __name__ == "__main__":
	try:
		main()
	except (ValueError, OSError) as error:
		print(f"FAIL: {error}", file=sys.stderr)
		raise SystemExit(1) from error
