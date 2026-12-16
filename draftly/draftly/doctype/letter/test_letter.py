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


class IntegrationTestLetterRules(IntegrationTestCase):
	"""Business rules. These insert real documents, so run them with a rollback (see tests note)."""

	def new_letter(self, **values):
		import frappe

		data = {
			"doctype": "Letter",
			"letter_template": frappe.db.get_value("Template", {"status": "Active"}, "name"),
			"candidate_name": "Test Candidate",
			"content": "<p>Dear Test Candidate</p>",
		}
		data.update(values)
		return frappe.get_doc(data)

	def test_needs_employee_or_candidate(self):
		import frappe

		letter = self.new_letter(candidate_name=None)
		self.assertRaises(frappe.ValidationError, letter.insert)

	def test_name_comes_from_series_and_title_is_filled(self):
		letter = self.new_letter().insert()
		self.assertTrue(letter.name.startswith("LTR-"))
		self.assertIn("Test Candidate", letter.title)

	def test_cannot_finalize_with_placeholder(self):
		import frappe

		letter = self.new_letter().insert()
		letter.status = "Finalized"
		letter.content = f"<p>{EMPTY_PLACEHOLDER}</p>"
		self.assertRaises(frappe.ValidationError, letter.save)

	def test_cannot_finalize_while_exit_clearance_pending(self):
		import frappe

		letter = self.new_letter(exit_clearance_status="Pending").insert()
		letter.status = "Finalized"
		self.assertRaises(frappe.ValidationError, letter.save)

	def test_print_only_when_finalized(self):
		import frappe

		letter = self.new_letter().insert()
		self.assertRaises(frappe.PermissionError, letter.before_print)
		letter.status = "Finalized"
		letter.save()
		letter.before_print()
		self.assertTrue(frappe.has_permission("Letter", "print", letter, user="Administrator"))

	def test_candidate_fills_template_fields(self):
		context = build_context({"candidate_name": "Asha", "candidate_position": "Intern"})
		self.assertEqual(context.employee_name, "Asha")
		self.assertEqual(context.designation, "Intern")

	def test_signatory_needs_signing_role(self):
		import frappe

		employee = frappe.db.get_value("Employee", {"user_id": ["is", "not set"]}, "name")
		if not employee:
			self.skipTest("no Employee without a user")
		letter = self.new_letter(signatory=employee)
		self.assertRaises(frappe.ValidationError, letter.insert)
