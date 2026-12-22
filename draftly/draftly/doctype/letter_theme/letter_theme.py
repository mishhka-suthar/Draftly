import json

import frappe
from frappe import _
from frappe.model.document import Document

from draftly.themes import LAYOUTS, resolve_theme


class LetterTheme(Document):
	def validate(self):
		if self.layout not in LAYOUTS or self.layout == "classic":
			frappe.throw(_("Choose Minimal, Modern or Elegant as the layout."))
		try:
			raw = json.loads(self.config) if self.config else {}
		except ValueError:
			frappe.throw(_("Design Settings is not valid JSON."))
		# keep only approved options; anything else is dropped
		self.config = json.dumps(resolve_theme(self.layout, raw)["params"])

	def on_update(self):
		if self.is_default:
			frappe.db.sql(
				"update `tabLetter Theme` set is_default=0 where company=%s and name<>%s",
				(self.company, self.name),
			)
