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
		integration(environment, config["site_name"], config["app_name"])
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
		run([ruff, *arguments, "--config", str(ROOT / "ruff.toml"), str(ROOT)])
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
		r"ignore_permissions\s*=\s*True",
		r"allow_guest\s*=\s*True",
		r"frappe\.db\.(commit|rollback)\s*\(",
		r"frappe\.db\.sql\s*\(",
		r"\b(eval|exec)\s*\(",
	]
	for file in app.rglob("*.py"):
		# Ignore scaffold comments, scan active code for review-required mechanisms.
		tree = ast.parse(file.read_text())
		code = ast.unparse(tree)
		if any(re.search(pattern, code) for pattern in patterns):
			raise ValueError(f"Security-sensitive pattern requires review and a scoped policy change: {file}")
	print("PASS: app security pattern checks (not a complete security audit)")


def integration(environment, site, app):
	code = (ROOT / "scripts/harness/site_smoke.py").read_text()
	environment.python(code, [site, app])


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
	integration(environment, site, config["app_name"])
	environment.site(site, "migrate")
	result = environment.site(site, "run-tests", "--app", config["app_name"], capture=True)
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
