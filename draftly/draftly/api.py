import frappe

from draftly.draftly.rendering import EMPTY_PLACEHOLDER, render


@frappe.whitelist()
def render_letter_content_from_fields(template, doc):
	"""Render a template from the Letter form's current values."""
	doc = frappe.parse_json(doc) if isinstance(doc, str) else doc
	return render(template, doc or {})


# ---- WhatsApp click-to-chat (wa.me); no WhatsApp API, tokens or webhooks ----
import re
import secrets
import string
from urllib.parse import quote

from frappe import _
from frappe.rate_limiter import rate_limit
from frappe.utils import add_to_date, get_datetime, get_url, now_datetime

COUNTRY_CODE = "91"
LINK_VALID_DAYS = 7
_TOKEN_RE = re.compile(r"^[A-Za-z0-9]{32}$")


def _clean_phone(raw):
	digits = re.sub(r"\D", "", raw or "")
	if len(digits) == 11 and digits.startswith("0"):
		digits = digits[1:]
	if len(digits) == 10:
		digits = COUNTRY_CODE + digits
	if not (len(digits) == 12 and digits.startswith(COUNTRY_CODE) and digits[2] in "6789"):
		frappe.throw(
			_("The Mobile field (Employee > Address & Contacts) is empty or not a valid 10-digit number.")
		)
	return digits


@frappe.whitelist()
def get_whatsapp_link(name):
	doc = frappe.get_doc("Letter", name)
	doc.check_permission("write")
	if doc.docstatus != 1 or doc.status != "Finalized":
		frappe.throw(_("Only an approved, issued letter can be shared."))
	phone = _clean_phone(frappe.db.get_value("Employee", doc.employee, "cell_number"))

	# letters only, so WhatsApp never mistakes a run of digits in the token for a phone number
	token = "".join(secrets.choice(string.ascii_letters) for _ in range(32))
	doc.db_set(
		{
			"share_token": token,
			"share_expiry": add_to_date(now_datetime(), days=LINK_VALID_DAYS),
			"whatsapp_status": "Link Opened",
		},
		update_modified=False,
	)
	url = f"{get_url()}/api/method/draftly.draftly.api.download_letter?token={token}"
	# the link sits alone on its own line so WhatsApp turns it into a tappable link
	message = _("Hello {0},\n\nPlease find your letter here (link valid for {1} days):\n\n{2}\n").format(
		doc.employee_name or "", LINK_VALID_DAYS, url
	)
	return f"https://wa.me/{phone}?text={quote(message, safe='')}"


@frappe.whitelist()
def mark_whatsapp_sent(name):
	doc = frappe.get_doc("Letter", name)
	doc.check_permission("write")
	doc.db_set("whatsapp_status", "Marked Sent", update_modified=False)


@frappe.whitelist(allow_guest=True)
@rate_limit(limit=20, seconds=60)
def download_letter(token=None):
	if not token or not _TOKEN_RE.match(token):
		raise frappe.PermissionError
	row = frappe.db.get_value(
		"Letter", {"share_token": token}, ["name", "share_expiry", "status", "docstatus"], as_dict=True
	)
	if (
		not row
		or row.docstatus != 1
		or row.status != "Finalized"
		or not row.share_expiry
		or get_datetime(row.share_expiry) < now_datetime()
	):
		raise frappe.PermissionError
	# token verified: render the PDF without the visitor's permissions
	pf = frappe.db.get_value("Print Format", "Letter Print Format", "name")
	frappe.local.response.filename = f"{row.name}.pdf"
	visitor = frappe.session.user
	frappe.set_user("Administrator")
	try:
		frappe.local.response.filecontent = frappe.get_print("Letter", row.name, print_format=pf, as_pdf=True)
	finally:
		frappe.set_user(visitor)
	frappe.local.response.type = "pdf"
