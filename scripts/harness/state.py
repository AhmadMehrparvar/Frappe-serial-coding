"""Validate feature state and dependency integrity."""

import re

from common import ROOT, load

STATES = {"pending", "in_progress", "blocked", "verified"}


def check(root=ROOT):
	features = load(root / "feature_list.json")["features"]
	by_id = {feature["id"]: feature for feature in features}
	if not features or len(by_id) != len(features):
		raise ValueError("Feature IDs must be unique and the list must not be empty")
	if sum(feature["status"] == "in_progress" for feature in features) > 1:
		raise ValueError("Only one feature may be in progress")
	for feature in features:
		for field in ("id", "name", "description", "acceptance_criteria", "verification_method"):
			if not feature.get(field):
				raise ValueError(f"Feature is missing {field}")
		if not re.fullmatch(r"feat-[0-9]+", feature["id"]):
			raise ValueError("Feature IDs must use feat-NNN")
		criteria = feature["acceptance_criteria"]
		if not isinstance(criteria, list) or not all(isinstance(item, str) and item for item in criteria):
			raise ValueError("Acceptance criteria must be a nonempty list of strings")
		dependencies = feature["dependencies"]
		if not isinstance(dependencies, list) or len(dependencies) != len(set(dependencies)):
			raise ValueError("Dependencies must be a list of unique IDs")
		if feature["status"] not in STATES:
			raise ValueError("Invalid feature state")
		if feature["status"] == "verified" and not feature.get("evidence"):
			raise ValueError("Verified features require evidence")
		for dependency in feature["dependencies"]:
			if dependency not in by_id or dependency == feature["id"]:
				raise ValueError("Unknown or self dependency")
			if feature["status"] in {"verified", "in_progress"} and by_id[dependency]["status"] != "verified":
				raise ValueError("Active or verified feature has unfinished dependencies")
		visit(feature["id"], by_id, set())
	print(f"PASS: {len(features)} features, evidence and dependencies")


def visit(identifier, by_id, seen):
	if identifier in seen:
		raise ValueError("Feature dependency cycle")
	for dependency in by_id[identifier]["dependencies"]:
		if dependency not in by_id:
			raise ValueError("Unknown dependency")
		visit(dependency, by_id, seen | {identifier})
