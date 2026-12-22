import json
import unittest

import frappe

from draftly import themes
from draftly.themes import PRESETS


def issued():
	return frappe.get_doc(
		"Letter", frappe.get_all("Letter", filters={"docstatus": 1, "status": "Finalized"}, limit=1)[0].name
	)


class TestPrintDesigns(unittest.TestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		frappe.local.form_dict.pop("draftly_layout", None)
		frappe.local.form_dict.pop("draftly_params", None)
		self.doc = issued()
		self.doc.db_set({"design_layout": "", "design_params": "", "design_theme": ""}, update_modified=False)
		self.doc.reload()

	def tearDown(self):
		frappe.local.form_dict.pop("draftly_layout", None)
		frappe.local.form_dict.pop("draftly_params", None)
		frappe.db.rollback()

	def test_resolution_order(self):
		d = frappe.get_doc("Letter", self.doc.name)
		self.assertEqual(themes.draftly_theme(d)["layout"], "classic")
		# company default applies to drafts only; issued letters stay Classic
		frappe.get_doc(
			{
				"doctype": "Letter Theme",
				"theme_name": "D",
				"company": d.company,
				"theme_type": "Custom",
				"layout": "elegant",
				"is_default": 1,
				"config": "{}",
			}
		).insert()
		self.assertEqual(themes.draftly_theme(d)["layout"], "classic")
		d.docstatus = 0
		self.assertEqual(themes.draftly_theme(d)["layout"], "elegant")
		d.docstatus = 1
		# saved design on the letter beats the default; request parameters beat both
		themes.set_letter_design(d.name, "modern", json.dumps({"density": "compact"}))
		d.reload()
		self.assertEqual(themes.draftly_theme(d)["layout"], "modern")
		self.assertEqual(themes.draftly_theme(d)["params"]["density"], "compact")
		frappe.local.form_dict["draftly_layout"] = "minimal"
		self.assertEqual(themes.draftly_theme(d)["layout"], "minimal")

	def test_set_design_validates_and_leaves_content_alone(self):
		before = frappe.db.get_value(
			"Letter", self.doc.name, ["content", "modified", "employee_name", "status"], as_dict=True
		)
		r = themes.set_letter_design(
			self.doc.name, "elegant", json.dumps({"density": "airy", "evil": "<script>", "rule": "x"})
		)
		self.assertNotIn("evil", r["params"])
		self.assertEqual(r["params"]["rule"], PRESETS["elegant"]["rule"])
		after = frappe.db.get_value(
			"Letter", self.doc.name, ["content", "modified", "employee_name", "status"], as_dict=True
		)
		self.assertEqual(before, after)
		self.assertTrue(
			frappe.db.exists(
				"Comment",
				{
					"reference_doctype": "Letter",
					"reference_name": self.doc.name,
					"content": ["like", "%Print design set%"],
				},
			)
		)
		with self.assertRaises(frappe.ValidationError):
			themes.set_letter_design(self.doc.name, "<b>x</b>", "{}")

	def test_colours_are_per_letter(self):
		co = frappe.db.get_value("Company", self.doc.company, "draftly_primary_colour")
		themes.set_letter_colours(self.doc.name, "#112233", "#445566", "#778899")
		self.assertEqual(frappe.db.get_value("Letter", self.doc.name, "override_primary_colour"), "#112233")
		self.assertEqual(frappe.db.get_value("Company", self.doc.company, "draftly_primary_colour"), co)
		with self.assertRaises(frappe.ValidationError):
			themes.set_letter_colours(self.doc.name, "red", "#445566", "#778899")

	def test_permissions(self):
		frappe.set_user("Guest")
		for fn, args in (
			(themes.set_letter_design, (self.doc.name, "modern")),
			(themes.get_design_dialog_data, (self.doc.name,)),
			(themes.set_letter_colours, (self.doc.name, "#111111", "#222222", "#333333")),
		):
			with self.assertRaises(frappe.PermissionError):
				fn(*args)

	def test_dialog_data_and_branding_flag(self):
		d = themes.get_design_dialog_data(self.doc.name)
		self.assertEqual(
			set(d), {"company", "category", "has_branding", "colours", "current", "custom_themes"}
		)
		self.assertFalse(themes.has_branding(None))

	def test_preview_matches_saved_design_pdf(self):
		from frappe.utils.print_format import download_pdf

		params = json.dumps({"density": "compact", "rule": "bold"})
		frappe.local.form_dict.update({"draftly_layout": "modern", "draftly_params": params})
		download_pdf("Letter", self.doc.name, "Letter Print Format", no_letterhead=1)
		preview = frappe.local.response.filecontent
		frappe.local.form_dict.pop("draftly_layout")
		frappe.local.form_dict.pop("draftly_params")
		themes.set_letter_design(self.doc.name, "modern", params)
		download_pdf("Letter", self.doc.name, "Letter Print Format", no_letterhead=1)
		self.assertEqual(preview, frappe.local.response.filecontent)
		self.assertTrue(preview.startswith(b"%PDF"))


class TestCustomEditor(unittest.TestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		self.doc = issued()

	def tearDown(self):
		frappe.local.form_dict.pop("draftly_layout", None)
		frappe.local.form_dict.pop("draftly_params", None)
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def test_new_options_are_validated(self):
		t = themes.resolve_theme(
			"modern",
			{
				"text_size": "large",
				"margins": "wide",
				"logo": "hide",
				"colours": {"primary": "#112233", "secondary": "#445566", "accent": "#778899"},
			},
		)
		self.assertEqual(
			(t["params"]["text_size"], t["params"]["margins"], t["params"]["logo"]), ("large", "wide", "hide")
		)
		self.assertEqual(t["mx"], 5)
		self.assertFalse(t["show_logo"])
		self.assertEqual(t["c"]["accent"], "#778899")
		base = themes.resolve_theme("modern", {})
		self.assertAlmostEqual(t["size"] - base["size"], 0.6)
		bad = themes.resolve_theme(
			"modern",
			{
				"text_size": "huge",
				"margins": "<b>",
				"logo": 1,
				"colours": {"primary": "red", "secondary": "#445566", "accent": "#778899"},
			},
		)
		self.assertEqual(
			(bad["params"]["text_size"], bad["params"]["margins"], bad["params"]["logo"]),
			("normal", "normal", "show"),
		)
		self.assertNotIn("colours", bad["params"])
		self.assertNotIn(
			"colours",
			themes.resolve_theme(
				"classic", {"colours": {"primary": "#112233", "secondary": "#445566", "accent": "#778899"}}
			)["params"],
		)

	def test_editor_settings_change_the_pdf_and_match_after_saving(self):
		def pdf(layout, params):
			frappe.local.form_dict.update({"draftly_layout": layout, "draftly_params": json.dumps(params)})
			html = frappe.get_print("Letter", self.doc.name, "Letter Print Format", no_letterhead=1)
			return frappe.utils.pdf.get_pdf(html)

		import fitz

		for layout in ("minimal", "modern", "elegant"):
			params = {
				"text_size": "large",
				"margins": "wide",
				"logo": "hide",
				"density": "airy",
				"colours": {"primary": "#7A1F3D", "secondary": "#C44569", "accent": "#F8B500"},
			}
			a, b = pdf(layout, {}), pdf(layout, params)
			self.assertNotEqual(a, b, layout)
			pages = fitz.open(stream=b, filetype="pdf")
			self.assertLessEqual(len(pages), 3, layout)
			for p in pages:  # nothing runs off the page
				for blk in p.get_text("blocks"):
					self.assertGreaterEqual(blk[0], 5, layout)
					self.assertLessEqual(blk[2], p.rect.width - 5, layout)
			# the preview URL and the saved design give the same PDF
			frappe.local.form_dict.pop("draftly_layout")
			frappe.local.form_dict.pop("draftly_params")
			themes.set_letter_design(self.doc.name, layout, json.dumps(params))
			html = frappe.get_print("Letter", self.doc.name, "Letter Print Format", no_letterhead=1)
			self.assertEqual(frappe.utils.pdf.get_pdf(html), b, layout)

	def test_save_theme_permissions(self):
		args = dict(
			company=self.doc.company,
			theme_name="Plum",
			layout="elegant",
			params=json.dumps({"ornament": "line", "evil": "x"}),
		)
		u = frappe.get_doc(
			{
				"doctype": "User",
				"email": "plain.editor@example.com",
				"first_name": "Plain",
				"send_welcome_email": 0,
				"roles": [{"role": "Draftly User"}],
			}
		).insert(ignore_permissions=True)
		frappe.set_user(u.name)
		with self.assertRaises(frappe.PermissionError):
			themes.save_custom_theme(**args)
		frappe.set_user("Administrator")
		r = themes.save_custom_theme(**args, make_default=1)
		self.assertNotIn("evil", r["params"])
		self.assertEqual(frappe.db.get_value("Letter Theme", r["name"], "is_default"), 1)
		with self.assertRaises(frappe.ValidationError):
			themes.save_custom_theme(**args)
		with self.assertRaises(frappe.ValidationError):
			themes.save_custom_theme(**{**args, "theme_name": " ", "layout": "classic"})
		with self.assertRaises(frappe.ValidationError):
			themes.save_custom_theme(**{**args, "theme_name": "Other", "layout": "classic"})


class TestOptimisation(unittest.TestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		self.doc = issued()

	def tearDown(self):
		frappe.local.response.pop("filecontent", None)
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def _preview(self, layout, params):
		themes.preview_pdf(self.doc.name, layout, json.dumps(params))
		return frappe.local.response["filecontent"]

	def test_preview_is_cached_and_matches_saved_design(self):
		import fitz

		uniq = frappe.generate_hash(length=6).upper()
		uniq = "#" + "".join(str(int(ch, 16) % 10) for ch in uniq)  # a colour no earlier run has cached
		params = {
			"density": "airy",
			"colours": {"primary": uniq, "secondary": "#C44569", "accent": "#F8B500"},
		}
		a = self._preview("modern", params)
		calls = []
		orig = frappe.get_print
		frappe.get_print = lambda *x, **k: calls.append(1) or orig(*x, **k)
		try:
			b = self._preview("modern", params)
			self.assertEqual(calls, [])  # second request came from the cache
			c = self._preview("modern", {**params, "density": "compact", "rule": "thin"})
			self.assertEqual(len(calls), 1)  # a different setting is rendered afresh
		finally:
			frappe.get_print = orig
		self.assertEqual(a, b)
		self.assertNotEqual(a, c)
		themes.set_letter_design(self.doc.name, "modern", json.dumps(params))
		html = frappe.get_print("Letter", self.doc.name, "Letter Print Format", no_letterhead=1)
		self.assertEqual(frappe.utils.pdf.get_pdf(html), a)

	def test_cache_follows_company_colours(self):
		a = self._preview("minimal", {})
		frappe.db.set_value("Company", self.doc.company, "draftly_accent_colour", "#00AA55")
		self.assertNotEqual(a, self._preview("minimal", {}))

	def test_preview_respects_print_permission(self):
		draft = frappe.get_all("Letter", filters={"docstatus": 0}, pluck="name", limit=1)
		if draft:
			with self.assertRaises(frappe.PermissionError):
				themes.preview_pdf(draft[0], "minimal", "{}")
		u = frappe.get_doc(
			{"doctype": "User", "email": "no.role@example.com", "first_name": "No", "send_welcome_email": 0}
		).insert(ignore_permissions=True)
		frappe.set_user(u.name)
		with self.assertRaises(frappe.PermissionError):
			themes.preview_pdf(self.doc.name, "minimal", "{}")

	def test_extreme_settings_have_no_blank_or_clipped_pages(self):
		import fitz

		for layout in ("minimal", "modern", "elegant"):
			for extra in (
				{"text_size": "large", "margins": "wide", "density": "airy"},
				{
					"text_size": "small",
					"margins": "narrow",
					"density": "compact",
					"logo": "hide",
					"closing_strip": "off",
				},
			):
				pdf = fitz.open(stream=self._preview(layout, extra), filetype="pdf")
				self.assertLessEqual(len(pdf), 3, (layout, extra))
				for p in pdf:
					self.assertTrue(p.get_text().strip(), (layout, extra, "blank page"))
					for blk in p.get_text("blocks"):
						self.assertGreaterEqual(blk[0], 5, (layout, extra))
						self.assertLessEqual(blk[2], p.rect.width - 5, (layout, extra))

	def test_site_wide_ai_cap(self):
		from draftly import theme_ai

		frappe.cache().set_value(
			f"draftly_theme_ai_day:{frappe.utils.today()}", theme_ai.DAILY_SITE_LIMIT, expires_in_sec=60
		)
		try:
			self.assertFalse(theme_ai._rate_ok())
		finally:
			frappe.cache().delete_value(f"draftly_theme_ai_day:{frappe.utils.today()}")


class TestPreviewImage(unittest.TestCase):
	def test_thumbnail_is_a_png_of_the_preview(self):
		frappe.set_user("Administrator")
		d = issued()
		for layout in ("classic", "minimal", "modern", "elegant"):
			themes.preview_image(d.name, layout, "{}")
			png = frappe.local.response["filecontent"]
			self.assertEqual(png[:8], b"\x89PNG\r\n\x1a\n", layout)
			self.assertEqual(frappe.local.response["filename"], "preview.png")
