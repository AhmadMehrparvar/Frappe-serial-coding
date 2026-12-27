import unittest
from unittest.mock import Mock, patch

import frappe

from hamers_item_coding.eiva_cfo_reporting.voucher_subtypes import resolve_subtype, validate_mapping


class VoucherSubtypeTests(unittest.TestCase):
	def test_source_subtype_is_used_and_access_checked_once(self):
		row = frappe._dict(voucher_type="Payment Entry", voucher_no="PAY-1", voucher_subtype="Old")
		doc = Mock()
		doc.get_voucher_subtype.return_value = "Receive"
		with (
			patch("frappe.db", Mock(exists=Mock(return_value=True))),
			patch("frappe.get_doc", return_value=doc),
		):
			cache = {}
			self.assertEqual(resolve_subtype(row, cache), "Receive")
			self.assertEqual(resolve_subtype(row, cache), "Receive")
		doc.check_permission.assert_called_once_with("read")

	def test_denied_source_does_not_return_stored_value(self):
		row = frappe._dict(voucher_type="Payment Entry", voucher_no="PAY-1", voucher_subtype="Receive")
		doc = Mock()
		doc.check_permission.side_effect = frappe.PermissionError
		with (
			patch("frappe.db", Mock(exists=Mock(return_value=True))),
			patch("frappe.get_doc", return_value=doc),
		):
			with self.assertRaises(frappe.PermissionError):
				resolve_subtype(row, {})

	def test_mapping_rejects_unknown_subtype(self):
		row = frappe._dict(category="Treasury", voucher_type="Payment Entry", voucher_subtype="Bogus")
		with (
			patch(
				"hamers_item_coding.eiva_cfo_reporting.voucher_subtypes.subtype_options", return_value=["Pay"]
			),
			patch("hamers_item_coding.eiva_cfo_reporting.voucher_subtypes._", side_effect=lambda text: text),
			patch("frappe.throw", side_effect=frappe.ValidationError),
		):
			with self.assertRaises(frappe.ValidationError):
				validate_mapping(row)
