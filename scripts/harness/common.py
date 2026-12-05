"""Small shared helpers for host-side harness tools."""

import hashlib
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def run(args, **kwargs):
	return subprocess.run(args, check=True, text=True, **kwargs)


def load(path):
	return json.loads(Path(path).read_text())


def save(path, value):
	path = Path(path)
	path.parent.mkdir(parents=True, exist_ok=True)
	temporary = path.with_suffix(path.suffix + ".tmp")
	temporary.write_text(json.dumps(value, indent=2) + "\n")
	temporary.replace(path)


def digest(path):
	hash_value = hashlib.sha256()
	for file in sorted(Path(path).rglob("*")):
		if file.is_symlink():
			raise ValueError(f"Skill symlinks are not permitted: {file}")
		if file.is_file():
			hash_value.update(file.relative_to(path).as_posix().encode() + b"\0" + file.read_bytes() + b"\0")
	return hash_value.hexdigest()


def project(root=ROOT):
	config = load(root / ".harness/project.json")
	local = root / ".harness/local.json"
	if local.exists():
		overrides = load(local)
		if "framework_version" in config:
			runtime_fields = {"manager", "bench_path", "bench_name", "site_name"}
			if set(overrides) - runtime_fields:
				raise ValueError("Local configuration may only select a Bench and site")
		config.update(overrides)
	return config


def formatter():
	ruff = os.environ.get("RUFF_BIN") or shutil.which("ruff")
	if not ruff:
		raise ValueError("Install requirements-dev.txt and add its virtual environment to PATH")
	return ruff


def format_scaffold(target, app):
	"""Normalize only the package just created by native Frappe tooling."""
	run([formatter(), "format", "--config", str(ROOT / "ruff.toml"), str(target / app)])


def validate_config(config):
	if config.get("manager") not in {"fm", "bench"}:
		raise ValueError("manager must be fm or bench")
	for field in ["bench_name", "site_name"]:
		if field == "bench_name" and config["manager"] == "bench" and field not in config:
			continue
		value = config.get(field, "")
		if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}", value) or ".." in value:
			raise ValueError(f"Invalid {field}")
