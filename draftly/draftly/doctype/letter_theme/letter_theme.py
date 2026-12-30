import json

import frappe
from frappe import _
from frappe.model.document import Document

from draftly.themes import FONT_CHOICES, LAYOUTS, resolve_theme


class LetterTheme(Document):
	def validate(self):
		if self.layout not in LAYOUTS or self.layout == "classic":
			frappe.throw(_("Choose Minimal, Modern or Elegant as the layout."))
		try:
			raw = json.loads(self.config) if self.config else {}
		except ValueError:
			frappe.throw(_("Design Settings is not valid JSON."))
		raw = raw if isinstance(raw, dict) else {}
		keys = {choice[0]: key for key, choice in FONT_CHOICES.items()}
		if self.font in keys:  # the Font field wins over the JSON
			raw["font"] = keys[self.font]
		# keep only approved options; anything else is dropped
		params = resolve_theme(self.layout, raw)["params"]
		self.font = FONT_CHOICES[params["font"]][0]
		self.config = json.dumps(params)

	def on_update(self):
		if self.is_default:
			frappe.db.sql(
				"update `tabLetter Theme` set is_default=0 where company=%s and name<>%s",
				(self.company, self.name),
			)
