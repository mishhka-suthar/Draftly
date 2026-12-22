import json
import unittest
from unittest.mock import patch

import frappe

from draftly import theme_ai
from draftly.themes import PRESETS, VOCAB


def _company():
	return frappe.db.get_value("Company", {}, "name")


class TestThemeAI(unittest.TestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		self.co = _company()
		frappe.cache().delete_value("draftly_theme_ai:Administrator")

	def _opts(self, **kw):
		return theme_ai.design_options(self.co, "Test Letter " + frappe.generate_hash(length=6), **kw)

	def test_valid_ai_response_is_used_and_cached(self):
		reply = json.dumps(
			{
				"minimal": {"density": "airy", "rule": "thin", "ornament": "line"},
				"modern": {"density": "compact", "rule": "bold", "ornament": "square", "closing_strip": "on"},
				"elegant": {"density": "airy", "rule": "medium", "ornament": "diamond"},
			}
		)
		lt = "Cache Test " + frappe.generate_hash(length=6)
		with patch("draftly.ai.chat", return_value=reply) as m:
			a = theme_ai.design_options(self.co, lt)
			b = theme_ai.design_options(self.co, lt)
			self.assertEqual(m.call_count, 1)  # second call served from cache
		self.assertEqual(a["source"], "ai")
		self.assertEqual(b["source"], "cache")
		self.assertEqual(len(a["options"]), 3)
		self.assertEqual(a["options"][0]["params"]["density"], "airy")

	def test_hostile_values_are_discarded(self):
		reply = json.dumps(
			{
				"minimal": {
					"font_pair": "<script>",
					"density": "airy; x",
					"rule": "url(http://x)",
					"ornament": 5,
				},
				"modern": "not an object",
				"elegant": {"font_pair": "serif", "evil": "<b>"},
			}
		)
		with patch("draftly.ai.chat", return_value=reply):
			r = self._opts()
		for o in r["options"]:
			for k, v in o["params"].items():
				self.assertIn(v, VOCAB[k])
			self.assertNotIn("evil", o["params"])
		self.assertEqual(r["options"][0]["params"], PRESETS["minimal"])

	def test_failures_fall_back_to_presets(self):
		for err in (RuntimeError("AI key not set"), ValueError("x"), TimeoutError()):
			with patch("draftly.ai.chat", side_effect=err):
				r = self._opts()
			self.assertEqual(r["source"], "preset")
			self.assertEqual([o["params"] for o in r["options"]], [PRESETS[k] for k in theme_ai.FAMILIES])
		for junk in ("garbage, no json", "", "{}", '{"minimal": "x"}'):
			with patch("draftly.ai.chat", return_value=junk):
				r = self._opts()
			self.assertEqual(r["source"], "preset")
			self.assertEqual(r["options"][1]["params"], PRESETS["modern"])

	def test_prompt_has_no_letter_data(self):
		with patch("draftly.ai.chat", return_value="{}") as m:
			self._opts()
		sent = " ".join(str(a) for a in m.call_args[0])
		self.assertIn("Brand colours", sent)
		self.assertNotIn(self.co, sent)  # not even the company name

	def test_hourly_limit_falls_back(self):
		frappe.cache().set_value("draftly_theme_ai:Administrator", theme_ai.HOURLY_LIMIT, expires_in_sec=60)
		with patch("draftly.ai.chat", return_value="{}") as m:
			r = self._opts()
		self.assertEqual(r["source"], "preset")
		m.assert_not_called()

	def test_palette_validation(self):
		with patch(
			"draftly.ai.chat", return_value='{"primary":"#112244","secondary":"#88AACC","accent":"#C99A3D"}'
		):
			self.assertEqual(theme_ai.suggest_palette("calm blue")["source"], "ai")
		for bad in (
			'{"primary":"#FFFFFF","secondary":"#000000","accent":"#C99A3D"}',
			'{"primary":"red"}',
			"nope",
		):
			with patch("draftly.ai.chat", return_value=bad):
				self.assertEqual(theme_ai.suggest_palette("x")["source"], "default")

	def test_theme_doctype_validates_and_single_default(self):
		def mk(default, cfg):
			return frappe.get_doc(
				{
					"doctype": "Letter Theme",
					"theme_name": "T",
					"company": self.co,
					"theme_type": "Custom",
					"layout": "modern",
					"is_default": default,
					"config": json.dumps(cfg),
				}
			).insert()

		a = mk(1, {"density": "airy", "evil": "x", "rule": "zzz"})
		self.assertEqual(json.loads(a.config)["density"], "airy")
		self.assertNotIn("evil", json.loads(a.config))
		self.assertEqual(json.loads(a.config)["rule"], PRESETS["modern"]["rule"])
		b = mk(1, {})
		self.assertEqual(frappe.db.get_value("Letter Theme", a.name, "is_default"), 0)
		self.assertEqual(frappe.db.get_value("Letter Theme", b.name, "is_default"), 1)
		with self.assertRaises(frappe.ValidationError):
			frappe.get_doc(
				{
					"doctype": "Letter Theme",
					"theme_name": "X",
					"company": self.co,
					"theme_type": "Custom",
					"layout": "classic",
				}
			).insert()

	def test_permissions(self):
		frappe.set_user("Guest")
		with self.assertRaises(frappe.PermissionError):
			theme_ai.design_options(self.co)
		with self.assertRaises(frappe.PermissionError):
			theme_ai.suggest_palette("x")
		frappe.set_user("Administrator")
