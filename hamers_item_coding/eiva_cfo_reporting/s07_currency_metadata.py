"""Correct native segmented currency column metadata for isolated previews."""

import re

from hamers_item_coding.eiva_cfo_reporting.s02_native_profit import UnsupportedNativeResult


def fix_segment_currency_columns(columns):
	"""Return copies; leave values and native core untouched."""
	if not isinstance(columns, list) or any(not isinstance(column, dict) for column in columns):
		raise UnsupportedNativeResult("Invalid native columns")
	fields = {column.get("fieldname") for column in columns}
	result = []
	for column in columns:
		copy = dict(column)
		name = copy.get("fieldname")
		if copy.get("fieldtype") == "Currency":
			match = re.fullmatch(r"(seg_\d+)_.*", name or "")
			if not match:
				raise UnsupportedNativeResult("Unrecognized segmented currency column")
			currency = f"{match.group(1)}_currency"
			if currency not in fields:
				raise UnsupportedNativeResult("Missing segment currency field")
			copy["options"] = currency
		result.append(copy)
	return result
