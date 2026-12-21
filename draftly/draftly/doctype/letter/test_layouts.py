import re
import unittest

import frappe

from draftly import themes

S = "{{ doc.content }}"


class TestLayouts(unittest.TestCase):
	def tearDown(self):
		frappe.local.form_dict.pop("draftly_layout", None)
		frappe.db.rollback()

	def make_letter(self, **kw):
		data = {
			"doctype": "Letter",
			"letter_template": frappe.db.get_value("Template", {"status": "Active"}, "name"),
			"employee": frappe.db.get_value("Employee", {"status": "Active"}, "name"),
			"content": "<p>Dear Test</p><p>Body text</p>",
		}
		data.update(kw)
		letter = frappe.get_doc(data).insert()
		letter.db_set("status", "Finalized")
		return letter

	def html(self, letter, layout=None):
		frappe.local.form_dict.pop("draftly_layout", None)
		if layout:
			frappe.local.form_dict["draftly_layout"] = layout
		return frappe.get_print("Letter", letter.name, print_format="Letter Print Format", as_pdf=False)

	def test_unknown_or_hostile_layout_falls_back_to_classic(self):
		for bad in ("", None, "nope", "../../etc/passwd", "minimal.html", "<script>", "MODERN"):
			self.assertEqual(themes.resolve_theme(bad)["layout"], "classic")

	def test_parameters_outside_the_vocabulary_are_replaced(self):
		t = themes.resolve_theme("modern", {"font_pair": "Comic; x", "density": "huge", "rule": "</style>", "ornament": "javascript:1"})
		self.assertEqual(t["params"], themes.PRESETS["modern"])
		t = themes.resolve_theme("elegant", {"font_pair": "serif", "density": "compact", "ornament": "none", "extra": "x"})
		self.assertEqual((t["params"]["font_pair"], t["params"]["density"], t["params"]["ornament"]), ("serif", "compact", "none"))
		self.assertNotIn("extra", t["params"])

	def test_each_layout_renders_the_letter(self):
		letter = self.make_letter(subject="Welcome")
		out = {name: self.html(letter, name) for name in themes.LAYOUTS}
		for name, html in out.items():
			self.assertIn("Body text", html, name)
			self.assertIn("Welcome", html, name)
		self.assertEqual(len({re.sub(r"\s+", "", h) for h in out.values()}), 4)  # four genuinely different outputs

	def test_default_is_classic(self):
		letter = self.make_letter()
		self.assertEqual(re.sub(r"\s+", "", self.html(letter)), re.sub(r"\s+", "", self.html(letter, "classic")))

	def test_user_text_is_escaped_for_new_layouts(self):
		# Frappe already strips tags from Data fields on save; this checks the layout helper itself
		view = themes.draftly_view(
			{"subject": "<script>alert(1)</script> & Co", "employee_name": "<b>A</b>", "designation": "<i>x</i>",
			 "signatory_name": "<u>S</u>", "creation": frappe.utils.now()}
		)
		for value in (view.subject, view.recipient_name, view.recipient_sub, view.signatory_name):
			self.assertNotIn("<", value)
		self.assertIn("&lt;script&gt;", view.subject)

	def test_colours_reach_the_layout(self):
		letter = self.make_letter(override_primary_colour="#123456", override_accent_colour="#ABCDEF")
		html = self.html(letter, "modern")
		self.assertIn("#123456", html)
		self.assertIn("#ABCDEF", html)

	def test_long_letter_has_no_blank_or_missing_pages(self):
		import fitz

		paras = "".join(f"<p>Para {i}: " + "lorem ipsum dolor sit amet " * 12 + "</p>" for i in range(1, 36))
		letter = self.make_letter(content=f'<div class="ql-editor read-mode">{paras}</div>')
		frappe.local.form_dict["draftly_layout"] = "modern"
		pdf = frappe.get_print("Letter", letter.name, print_format="Letter Print Format", as_pdf=True)
		doc = fitz.open(stream=pdf, filetype="pdf")
		text = [p.get_text() for p in doc]
		self.assertGreaterEqual(len(doc), 3)
		self.assertTrue(all(len(t.strip()) > 40 for t in text))
		joined = " ".join(text)
		self.assertTrue(all(f"Para {i}:" in joined for i in range(1, 36)))
