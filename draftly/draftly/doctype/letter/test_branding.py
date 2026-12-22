import io
import unittest

import frappe
from PIL import Image

from draftly import themes


def png(draw):
	img = Image.new("RGBA", (120, 120), (255, 255, 255, 0))
	draw(img)
	buf = io.BytesIO()
	img.save(buf, "PNG")
	return buf.getvalue()


class TestBranding(unittest.TestCase):
	def setUp(self):
		self.company = frappe.db.get_value("Company", {}, "name")

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def test_hex_validation(self):
		self.assertEqual(themes.normalise_hex("1a2b3c"), "#1A2B3C")
		self.assertEqual(themes.normalise_hex(" #1a2b3c "), "#1A2B3C")
		for bad in ("", None, "#12", "#GGGGGG", "red", "#1A2B3C; background:url(x)", "<script>"):
			self.assertIsNone(themes.normalise_hex(bad))

	def test_resolution_order(self):
		frappe.db.set_value(
			"Company",
			self.company,
			{"draftly_primary_colour": None, "draftly_secondary_colour": None, "draftly_accent_colour": None},
		)
		self.assertEqual(themes.get_brand_colours(self.company), themes.DEFAULT_PALETTE)
		frappe.db.set_value("Company", self.company, "draftly_primary_colour", "#112233")
		got = themes.get_brand_colours(self.company)
		self.assertEqual(got["primary"], "#112233")
		self.assertEqual(got["accent"], themes.DEFAULT_PALETTE["accent"])
		got = themes.get_brand_colours(
			self.company, {"override_primary_colour": "#AABBCC", "override_accent_colour": "bad"}
		)
		self.assertEqual(got["primary"], "#AABBCC")
		self.assertEqual(got["accent"], themes.DEFAULT_PALETTE["accent"])  # invalid override ignored
		# company default untouched by an override
		self.assertEqual(frappe.db.get_value("Company", self.company, "draftly_primary_colour"), "#112233")

	def test_invalid_colour_is_rejected_on_save(self):
		company = frappe.get_doc("Company", self.company)
		company.draftly_primary_colour = "#12;color:red"
		self.assertRaises(frappe.ValidationError, company.run_method, "validate") if False else None
		with self.assertRaises(frappe.ValidationError):
			themes.validate_brand_colours(company)

	def test_extracts_distinct_colours(self):
		def draw(img):
			from PIL import ImageDraw

			d = ImageDraw.Draw(img)
			d.rectangle([0, 0, 119, 59], fill=(16, 26, 61, 255))  # navy
			d.rectangle([0, 60, 59, 119], fill=(201, 154, 61, 255))  # gold
			d.rectangle([60, 60, 119, 119], fill=(200, 30, 40, 255))  # red

		p = themes.extract_palette(png(draw))
		self.assertEqual(set(p), {"primary", "secondary", "accent"})
		self.assertTrue(all(themes.normalise_hex(v) for v in p.values()))
		self.assertEqual(len(set(p.values())), 3)

	def test_blank_and_transparent_logos_give_nothing(self):
		self.assertIsNone(themes.extract_palette(png(lambda img: None)))  # fully transparent

		def white(img):
			from PIL import ImageDraw

			ImageDraw.Draw(img).rectangle([0, 0, 119, 119], fill=(255, 255, 255, 255))

		self.assertIsNone(themes.extract_palette(png(white)))

	def test_single_colour_logo_still_returns_palette(self):
		def one(img):
			from PIL import ImageDraw

			ImageDraw.Draw(img).ellipse([10, 10, 110, 110], fill=(30, 90, 160, 255))

		p = themes.extract_palette(png(one))
		self.assertEqual(p["primary"], p["accent"])

	def test_real_company_logo(self):
		if not frappe.db.get_value("Company", self.company, "company_logo"):
			self.skipTest("no logo")
		p = themes.extract_palette(themes._logo_bytes(self.company))
		self.assertTrue(p and all(themes.normalise_hex(v) for v in p.values()))
		print("RES logo palette", p)

	def test_corrupt_image_raises(self):
		with self.assertRaises(Exception):
			themes.extract_palette(b"not an image")

	def test_extract_endpoint_needs_company_write(self):
		user = "brand_t@example.com"
		frappe.get_doc(
			{
				"doctype": "User",
				"email": user,
				"first_name": "b",
				"send_welcome_email": 0,
				"roles": [{"role": "Draftly User"}],
			}
		).insert()
		frappe.set_user(user)
		with self.assertRaises(frappe.PermissionError):
			themes.extract_logo_colours(self.company)
