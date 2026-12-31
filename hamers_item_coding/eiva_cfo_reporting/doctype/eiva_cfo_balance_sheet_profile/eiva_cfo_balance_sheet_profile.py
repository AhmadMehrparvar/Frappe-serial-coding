import frappe
from frappe import _
from frappe.model.document import Document

from hamers_item_coding.eiva_cfo_reporting.retained_earnings import (
	ACCOUNT_FIELD,
	validate_retained_earnings_mapping,
)

from hamers_item_coding.eiva_cfo_reporting.s02_native_profit import UnsupportedNativeResult
from hamers_item_coding.eiva_cfo_reporting.s05_formula_coverage import UnsupportedFormula
from hamers_item_coding.eiva_cfo_reporting.s06_two_sided import (
	ROLES,
	SECTIONS,
	_template_digest,
	_validate_contract,
)


class EivaCFOBalanceSheetProfile(Document):
	def validate(self):
		frappe.has_permission("Company", "read", self.company, throw=True)
		template = frappe.get_doc("Financial Report Template", self.report_template)
		template.check_permission("read")
		validate_retained_earnings_mapping(
			self.company, [row.account for row in self.get(ACCOUNT_FIELD) or []]
		)
		self.template_digest = None
		if not self.enabled:
			return
		if template.disabled or template.report_type != "Balance Sheet":
			frappe.throw(_("Choose an enabled Balance Sheet template."))
		references = {role: (self.get(role) or "").strip() for role in ROLES | SECTIONS.keys()}
		if not all(references.values()) or len(set(references.values())) != len(references):
			frappe.throw(_("Enter distinct references for every Balance Sheet row."))
		rows = [row for row in template.rows if row.reference_code]
		by_code = {row.reference_code: row for row in rows}
		if len(rows) != len(by_code):
			frappe.throw(_("The template has duplicate references."))
		try:
			_validate_contract(template, by_code, references)
		except (UnsupportedNativeResult, UnsupportedFormula) as exc:
			frappe.throw(frappe.utils.escape_html(str(exc)))
		self.update(references)
		self.template_digest = _template_digest(template)
