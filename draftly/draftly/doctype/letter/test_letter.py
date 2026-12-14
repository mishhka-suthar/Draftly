from frappe.tests import IntegrationTestCase

from draftly.draftly.rendering import EMPTY_PLACEHOLDER, build_context

# Rendering needs no linked records, so skip auto-generated test data.
EXTRA_TEST_RECORD_DEPENDENCIES = []
IGNORE_TEST_RECORD_DEPENDENCIES = ["Template", "Employee", "Department", "Designation", "Branch", "Company", "Letter Category", "DocType"]


class IntegrationTestLetter(IntegrationTestCase):
	def test_missing_values_show_placeholder(self):
		context = build_context({"employee_name": "  ", "designation": None})
		self.assertEqual(context.employee_name, EMPTY_PLACEHOLDER)
		self.assertEqual(context.designation, EMPTY_PLACEHOLDER)
		self.assertEqual(context.no_such_field, EMPTY_PLACEHOLDER)

	def test_dates_print_in_full(self):
		context = build_context({"resignation_date": "2026-10-01"})
		self.assertEqual(str(context.resignation_date), "01 October 2026")

	def test_typed_text_is_escaped(self):
		context = build_context({"reason_for_leaving": "<b>x</b>"})
		self.assertNotIn("<b>", context.reason_for_leaving)
