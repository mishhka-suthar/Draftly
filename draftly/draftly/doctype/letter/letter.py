# Copyright (c) 2026, Mishhka Suthar and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document

from draftly.draftly.rendering import EMPTY_PLACEHOLDER

CHECKED_STATES = ("Pending Approval", "Finalized")


class Letter(Document):
	def before_insert(self):
		if not self.title:
			who = self.employee_name or self.employee or ""
			self.title = f"{self.letter_template} - {who}".strip(" -")

	def validate(self):
		self.validate_signatory()
		self.validate_template_rules()
		self.validate_content()

	def validate_signatory(self):
		if not self.signatory:
			return
		user = frappe.db.get_value("Employee", self.signatory, "user_id")
		roles = frappe.get_roles(user) if user else []
		if not {"Draftly Approver", "System Manager"} & set(roles):
			frappe.throw(
				_(
					"{0} cannot sign letters: the Employee needs a linked user with the Draftly Approver role."
				).format(frappe.bold(self.signatory))
			)

	def validate_template_rules(self):
		"""Rules driven by the template's checkboxes. Checked when a letter is sent for approval or approved."""
		if self.status not in CHECKED_STATES or not self.letter_template:
			return
		allow_past = frappe.db.get_value("Template", self.letter_template, "allow_past_dates")
		if not allow_past:
			today = frappe.utils.getdate()
			for fieldname in ("date_of_joining", "relieving_date"):
				value = self.get(fieldname)
				if value and frappe.utils.getdate(value) < today:
					frappe.throw(
						_(
							"{0} is in the past. The template {1} does not allow past dates, so this letter cannot be submitted."
						).format(
							frappe.bold(self.meta.get_label(fieldname)), frappe.bold(self.letter_template)
						)
					)
		if not self.hide_signatory and not self.signatory:
			frappe.throw(
				_(
					"Select a Signatory. The template {0} prints the signatory, so the letter cannot be submitted without one."
				).format(frappe.bold(self.letter_template))
			)

	def validate_content(self):
		if (
			self.status in CHECKED_STATES
			and not frappe.utils.strip_html(self.content or "").replace("&nbsp;", " ").strip()
		):
			frappe.throw(_("The letter content is empty. Add the content before sending it for approval."))

		if self.status in CHECKED_STATES and self.content and EMPTY_PLACEHOLDER in self.content:
			frappe.throw(
				_(
					"This letter still has unfilled {0} placeholders. Fill in the missing details before sending it for approval."
				).format(frappe.bold(EMPTY_PLACEHOLDER))
			)

		if self.status in CHECKED_STATES and self.exit_clearance_status == "Pending":
			frappe.throw(
				_("Exit clearance is still Pending. Complete it before sending this letter for approval.")
			)

	def before_submit(self):
		if self.status != "Finalized":
			frappe.throw(_("Only an approved letter can be submitted."))
		if frappe.session.user == self.owner and frappe.session.user != "Administrator":
			frappe.throw(_("You cannot approve a letter you created yourself."))

	def on_submit(self):
		self.archive_pdf()

	def archive_pdf(self):
		"""Attach the issued PDF to the letter. A failure is logged and never blocks issuing."""
		try:
			pf = frappe.db.get_value("Print Format", "Letter Print Format", "name")
			out = frappe.attach_print("Letter", self.name, print_format=pf, file_name=self.name)
			f = frappe.get_doc(
				{
					"doctype": "File",
					"file_name": out["fname"],
					"content": out["fcontent"],
					"attached_to_doctype": "Letter",
					"attached_to_name": self.name,
					"attached_to_field": "issued_pdf",
					"is_private": 1,
				}
			).insert(ignore_permissions=True)
			self.db_set("issued_pdf", f.file_url)
		except Exception:
			frappe.log_error(title=f"Draftly: PDF archive failed for {self.name}")

	def before_print(self, settings=None):
		if self.status != "Finalized":
			frappe.throw(
				_(
					"Letter {0} can only be printed or downloaded after its status is set to Finalized."
				).format(self.name),
				frappe.PermissionError,
			)


def recipient_email(doc):
	return frappe.db.get_value("Employee", doc.employee, "personal_email") or frappe.db.get_value(
		"Employee", doc.employee, "company_email"
	)


@frappe.whitelist()
def send_letter(name, email=None):
	"""Email the issued letter with its PDF attached and record who/when."""
	doc = frappe.get_doc("Letter", name)
	doc.check_permission("email")
	if doc.docstatus != 1 or doc.status != "Finalized":
		frappe.throw(_("Only an issued (submitted) letter can be sent."))
	to = email or recipient_email(doc)
	if not to:
		frappe.throw(_("No email address found for this recipient. Enter one to send the letter."))
	pf = frappe.db.get_value("Print Format", "Letter Print Format", "name")
	frappe.sendmail(
		recipients=[to],
		subject=doc.subject or doc.title or doc.name,
		message=_("Dear {0},<br><br>Please find your letter attached.").format(
			frappe.utils.escape_html(doc.employee_name or "")
		),
		attachments=[frappe.attach_print("Letter", doc.name, print_format=pf, file_name=doc.name)],
		reference_doctype="Letter",
		reference_name=doc.name,
	)
	doc.db_set({"sent_to": to, "sent_on": frappe.utils.now_datetime()})
	return to


def has_permission(doc, ptype=None, user=None, **kwargs):
	"""Printing, PDF download and email of a Letter are allowed only once it is Finalized."""
	if ptype in ("print", "email") and doc.status != "Finalized":
		return False
	return True
