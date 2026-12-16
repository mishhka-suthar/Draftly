# Copyright (c) 2026, Mishhka Suthar and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document

from draftly.draftly.rendering import EMPTY_PLACEHOLDER


class Letter(Document):
	def before_insert(self):
		if not self.title:
			who = self.employee_name or self.candidate_name or self.employee or ""
			self.title = f"{self.letter_template} - {who}".strip(" -")

	def validate(self):
		if not self.employee and not self.candidate_name:
			frappe.throw(_("Select an Employee, or enter a Candidate Name for people without an Employee record."))
		self.validate_signatory()
		self.validate_content()

	def validate_signatory(self):
		if not self.signatory:
			return
		user = frappe.db.get_value("Employee", self.signatory, "user_id")
		roles = frappe.get_roles(user) if user else []
		if not {"Draftly Approver", "System Manager"} & set(roles):
			frappe.throw(
				_("{0} cannot sign letters: the Employee needs a linked user with the Draftly Approver role.").format(
					frappe.bold(self.signatory)
				)
			)

	def validate_content(self):
		if self.status == "Finalized" and not frappe.utils.strip_html(self.content or "").replace("&nbsp;", " ").strip():
			frappe.throw(_("The letter content is empty. Add the content before marking it Finalized."))

		if self.status == "Finalized" and self.content and EMPTY_PLACEHOLDER in self.content:
			frappe.throw(
				_("This letter still has unfilled {0} placeholders. Fill in the missing details before marking it Finalized.").format(
					frappe.bold(EMPTY_PLACEHOLDER)
				)
			)

		if self.status == "Finalized" and self.exit_clearance_status == "Pending":
			frappe.throw(_("Exit clearance is still Pending. Complete it before marking this letter Finalized."))

	def before_print(self, settings=None):
		if self.status != "Finalized":
			frappe.throw(
				_("Letter {0} can only be printed or downloaded after its status is set to Finalized.").format(self.name),
				frappe.PermissionError,
			)


def has_permission(doc, ptype=None, user=None, **kwargs):
	"""Printing, PDF download and email of a Letter are allowed only once it is Finalized."""
	if ptype in ("print", "email") and doc.status != "Finalized":
		return False
	return True
