import unittest
from unittest.mock import Mock, patch

import frappe

from hamers_item_coding.eiva_cfo_reporting.s02_native_profit import UnsupportedNativeResult
from hamers_item_coding.eiva_cfo_reporting.s03_zero_liability import _verify_unrounded_liability


class UnroundedLiabilityTests(unittest.TestCase):
	def test_hidden_fraction_is_not_assumed_zero(self):
		account = frappe._dict(name="liability", opening_balance=0, dec_2025=0.0001)
		period = frappe._dict(key="dec_2025", to_date="2025-12-31")
		filters = frappe._dict(company="S00 Synthetic IRR", accumulated_values=1)
		native = Mock()
		native.filter_accounts.return_value = ([account], {"liability": account}, {})
		with patch(
			"hamers_item_coding.eiva_cfo_reporting.s03_zero_liability.frappe.get_all", return_value=[]
		):
			with self.assertRaisesRegex(UnsupportedNativeResult, "Unrounded liability"):
				_verify_unrounded_liability([account], [period], filters, native)
