# Copyright (c) 2026, Mishhka Suthar and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document

from draftly.draftly.rendering import EMPTY_PLACEHOLDER


class Letter(Document):
	def validate(self):
		if self.status == "Finalized" and self.content and EMPTY_PLACEHOLDER in self.content:
			frappe.throw(
				_("This letter still has unfilled {0} placeholders. Fill in the missing details before marking it Finalized.").format(
					frappe.bold(EMPTY_PLACEHOLDER)
				)
			)
