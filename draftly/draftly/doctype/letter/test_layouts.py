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
		t = themes.resolve_theme(
			"modern",
			{"font_pair": "Comic; x", "density": "huge", "rule": "</style>", "ornament": "javascript:1"},
		)
		self.assertEqual(t["params"], themes.PRESETS["modern"])
		t = themes.resolve_theme(
			"elegant", {"density": "compact", "ornament": "none", "extra": "x", "font_pair": "serif"}
		)
		self.assertEqual((t["params"]["density"], t["params"]["ornament"]), ("compact", "none"))
		self.assertNotIn("font_pair", t["params"])
		self.assertNotIn("extra", t["params"])

	def test_each_layout_renders_the_letter(self):
		letter = self.make_letter(subject="Welcome")
		out = {name: self.html(letter, name) for name in themes.LAYOUTS}
		for name, html in out.items():
			self.assertIn("Body text", html, name)
			self.assertIn("Welcome", html, name)
		self.assertEqual(
			len({re.sub(r"\s+", "", h) for h in out.values()}), 4
		)  # four genuinely different outputs

	def test_default_is_classic(self):
		letter = self.make_letter()
		self.assertEqual(
			re.sub(r"\s+", "", self.html(letter)), re.sub(r"\s+", "", self.html(letter, "classic"))
		)

	def test_user_text_is_escaped_for_new_layouts(self):
		# Frappe already strips tags from Data fields on save; this checks the layout helper itself
		view = themes.draftly_view(
			{
				"subject": "<script>alert(1)</script> & Co",
				"employee_name": "<b>A</b>",
				"designation": "<i>x</i>",
				"signatory_name": "<u>S</u>",
				"creation": frappe.utils.now(),
			}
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


class TestDesignQuality(unittest.TestCase):
	def tearDown(self):
		frappe.local.form_dict.pop("draftly_layout", None)
		frappe.db.rollback()

	def pdf(self, name, layout):
		import fitz

		frappe.local.form_dict["draftly_layout"] = layout
		data = frappe.get_print("Letter", name, "Letter Print Format", as_pdf=True, no_letterhead=1)
		frappe.local.form_dict.pop("draftly_layout", None)
		return fitz.open(stream=data, filetype="pdf")

	def issued(self):
		return frappe.get_all("Letter", filters={"docstatus": 1, "status": "Finalized"}, limit=1)[0].name

	def test_tidy_and_split_do_not_touch_saved_content(self):
		name = self.issued()
		before = frappe.db.get_value("Letter", name, "content")
		wrapped = (
			'<div class="ql-editor read-mode"><p>Dear A</p><p><br></p><p>Body</p><p>Regards<br>HR</p></div>'
		)
		clean = themes.tidy_content(wrapped)
		self.assertNotIn("ql-editor", clean)
		self.assertNotIn("<p><br></p>", clean)
		_head, tail = themes.split_tail(clean)
		self.assertEqual(tail, "<p>Regards<br>HR</p>")
		self.assertEqual(themes.split_tail("<ul><li>x</li></ul>"), ("<ul><li>x</li></ul>", ""))
		self.assertEqual(frappe.db.get_value("Letter", name, "content"), before)

	def test_brand_colours_are_made_legible(self):
		for primary in ("#F8DE6E", "#FFFFFF", "#101A46", "#FFE600"):
			t = themes.resolve_theme(
				"modern", None, {"primary": primary, "secondary": "#112233", "accent": "#FFEE00"}
			)
			self.assertGreaterEqual(themes._contrast_white(t["c"]["fill"]), 4.4, primary)
			self.assertGreaterEqual(themes._contrast_white(t["c"]["ink"]), 6.9, primary)
			self.assertGreaterEqual(themes._contrast_white(t["c"]["accent_ink"]), 4.4)

	def test_web_fonts_embed_with_distinct_weights(self):
		name = self.issued()
		fonts = lambda lay: {f[3] for p in self.pdf(name, lay) for f in p.get_fonts()}  # noqa: E731
		self.assertTrue({"Manrope-Bold", "Manrope-Regular"} <= fonts("modern"))
		self.assertTrue({"Lora-Regular", "PlayfairDisplay-SemiBold"} <= fonts("elegant"))
		self.assertTrue(any(f.startswith("Inter") for f in fonts("minimal")))
		for lay in ("minimal", "modern", "elegant"):
			self.assertFalse(any("DejaVu" in f for f in fonts(lay)), lay + " fell back to a system font")

	def test_every_page_has_a_footer_with_page_numbers(self):
		name = self.issued()
		for lay, pattern in (
			("minimal", r"Page\s+{p}\s+of\s+{n}"),
			("modern", r"{p}\s*/\s*{n}"),
			("elegant", r"{p}\s*/\s*{n}"),
		):
			doc = self.pdf(name, lay)
			for i, page in enumerate(doc, 1):
				self.assertRegex(page.get_text(), pattern.format(p=i, n=len(doc)), f"{lay} page {i}")

	def test_no_signature_block_when_there_is_no_signatory(self):
		name = self.issued()
		d = frappe.get_doc("Letter", name)
		self.assertFalse(d.signatory_name and d.signatory_title)  # legacy letter: hidden signatory
		d.db_set(
			{"hide_signatory": 1, "signatory_name": "", "signatory_designation": ""}, update_modified=False
		)
		for lay in ("minimal", "modern", "elegant"):
			text = " ".join(p.get_text() for p in self.pdf(name, lay)).lower()
			self.assertNotIn("authorised signatory", text, lay)

	def test_text_stays_inside_the_page_margins(self):
		name = self.issued()
		for lay, side in (("minimal", 15), ("modern", 20), ("elegant", 22)):
			for page in self.pdf(name, lay):
				width = page.rect.width
				for x0, _y0, x1, _y1, *_ in page.get_text("blocks"):
					self.assertGreaterEqual(x0, side * 72 / 25.4 - 2, lay)
					self.assertLessEqual(x1, width - side * 72 / 25.4 + 2, lay)
