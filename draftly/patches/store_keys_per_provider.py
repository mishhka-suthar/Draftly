import frappe
from frappe.utils.password import get_decrypted_password, remove_encrypted_password, set_encrypted_password

from draftly.draftly.doctype.draftly_settings.draftly_settings import FIELD, SECRET, key_field, stored_choice


def execute():
	"""Move the single saved AI key to the slot of the provider it was saved for."""
	key = get_decrypted_password(*SECRET, FIELD, raise_exception=False)
	if not key:
		return
	provider = stored_choice()[0]
	if provider:
		set_encrypted_password(*SECRET, key, key_field(provider))
	else:
		# we do not know which company it belongs to, so it has to be entered again
		frappe.db.set_single_value("Draftly Settings", "ai_key_status", "No key set")
	remove_encrypted_password(*SECRET, FIELD)
