"""App-owned exports for the disposable S07 preview."""

import frappe
from frappe import _

from hamers_item_coding.eiva_cfo_reporting.s07_preview import require_preview_access, run_preview

ROWS = (
	(("دارایی‌ها / Assets", "asset"), ("حقوق مالکانه / Equity", "equity")),
	(("جمع دارایی‌ها / Assets subtotal", "asset"), ("جمع حقوق مالکانه / Equity subtotal", "equity")),
	(None, ("بدهی‌ها / Liabilities", "liability")),
	(None, ("جمع بدهی‌ها / Liabilities subtotal", "liability")),
	(None, ("سود / زیان جاری / Current profit", "current_profit")),
	(None, ("سود سنوات بسته‌نشده / Unclosed profit", "unclosed_profit")),
	(
		("جمع کل دارایی‌ها / Total assets", "asset_total"),
		("جمع کل / Total equity and liabilities", "credit_total"),
	),
)


def output_data(result):
	"""Use S06 values without recalculation and keep unverified statuses visible."""
	years = result["years"]
	if not years or any(not y.get("prototype") or not y.get("presentation") for y in years):
		frappe.throw(_("نتیجه قابل خروجی نیست / Output unavailable for this result"))
	header = [
		"دارایی‌ها / Assets",
		*[f"{y['fiscal_year']} ({y['native']['currency']})" for y in years],
		"حقوق مالکانه و بدهی‌ها / Equity and liabilities",
		*[f"{y['fiscal_year']} ({y['native']['currency']})" for y in years],
	]
	rows = []
	for left, right in ROWS:
		row = []
		for side in (left, right):
			row.append(side[0] if side else "")
			row.extend([y["prototype"][side[1]] if side else None for y in years])
		rows.append(row)
	return {"result": result, "header": header, "rows": rows}


def spreadsheet_data(data):
	"""Keep amounts as numeric cells and include scope and validation status."""
	result = data["result"]
	rows = [
		["UNAPPROVED TEST PREVIEW / پیش‌نمایش آزمایشی تأییدنشده"],
		[
			"Company / شرکت",
			result["company"],
			"Finance Book / دفتر مالی",
			result["finance_book"] or "Default",
		],
	]
	for y in result["years"]:
		rows.extend(
			[
				[
					"Fiscal year",
					y["fiscal_year"],
					"Start",
					y["start_date"],
					"As of",
					y["as_of_date"],
					"Currency",
					y["native"]["currency"],
				],
				[
					"Selection",
					y["selection_coverage"]["status"],
					"Formula S05",
					y["formula_inclusion"]["status"],
					"Integrated formula",
					y["formula_inclusion"].get("integrated_status", "NOT VERIFIED"),
					"Profit semantics",
					y["native_profit_semantics"]["status"],
					"Semantic mapping",
					y.get("semantic_mapping_review", "NOT EVALUATED"),
					"Preview",
					y["overall_readiness"],
				],
			]
		)
	rows.extend([["Retained earnings: not separately identified"], data["header"], *data["rows"]])
	for y in result["years"]:
		rows.append(
			[
				"Difference / اختلاف",
				y["fiscal_year"],
				y["prototype"]["reconciliation_difference"],
				y["native"]["currency"],
			]
		)
	# xlsxwriter interprets strings beginning with = as formulas. Treat all
	# user-controlled labels as text instead of executable spreadsheet input.
	return [
		["'" + v if isinstance(v, str) and v.startswith(("=", "+", "-", "@")) else v for v in row]
		for row in rows
	]


@frappe.whitelist(methods=["GET"])
def download(fiscal_years: str, kind: str, finance_book: str = "", include_default_book_entries: int = 1):
	"""Recalculate under the same permissions before downloading a preview output."""
	require_preview_access()
	if kind != "xlsx":
		frappe.throw(_("PDF is unavailable. Use the browser print preview."))
	frappe.permissions.can_export("GL Entry", raise_exception=True)
	result = run_preview(fiscal_years, finance_book, include_default_book_entries, extra_fields=("kind",))
	data = output_data(result)
	from frappe.utils.xlsxutils import make_xlsx

	content = make_xlsx(spreadsheet_data(data), "Unapproved Preview").getvalue()
	frappe.response.filename = f"unapproved-balance-sheet.{kind}"
	frappe.response.filecontent = content
	frappe.response.type = "download"
