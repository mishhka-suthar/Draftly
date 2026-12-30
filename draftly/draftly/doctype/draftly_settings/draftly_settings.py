"""The AI API key is write-only: there is no field holding it and no method that returns it.

It is kept encrypted in Frappe's password store under SECRET, which is deliberately not a real
DocType, so `frappe.client.get_password` and the other document APIs cannot look it up."""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils.password import get_decrypted_password, remove_encrypted_password, set_encrypted_password

SECRET = ("Draftly Secret", "ai")
FIELD = "api_key"
ROLES = ("System Manager", "Draftly Manager")


class DraftlySettings(Document):
	pass


def stored_api_key():
	"""Server-side use only. Never whitelist this."""
	return get_decrypted_password(*SECRET, FIELD, raise_exception=False)


def _set_status(text):
	frappe.db.set_single_value("Draftly Settings", "ai_key_status", text)


@frappe.whitelist(methods=["POST"])
def set_api_key(api_key):
	frappe.only_for(ROLES)
	api_key = (api_key or "").strip()
	# Messages never include what was typed.
	if len(api_key) < 20 or len(api_key) > 500 or any(c.isspace() for c in api_key) or set(api_key) == {"*"}:
		frappe.throw(_("That does not look like an API key. Copy the whole key and try again."))
	set_encrypted_password(*SECRET, api_key, FIELD)
	_set_status(
		_("Key set by {0} on {1}").format(
			frappe.utils.get_fullname(), frappe.utils.format_datetime(frappe.utils.now_datetime())
		)
	)


@frappe.whitelist(methods=["POST"])
def remove_api_key():
	frappe.only_for(ROLES)
	remove_encrypted_password(*SECRET, FIELD)
	_set_status(_("No key set"))
