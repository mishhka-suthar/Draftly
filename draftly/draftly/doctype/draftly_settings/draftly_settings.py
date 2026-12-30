"""The AI API key is write-only: there is no field holding it and no method that returns it.

It is kept encrypted in Frappe's password store under SECRET, which is deliberately not a real
DocType, so `frappe.client.get_password` and the other document APIs cannot look it up."""

import re

import frappe
import requests
from frappe import _
from frappe.model.document import Document
from frappe.utils.password import get_decrypted_password, remove_encrypted_password, set_encrypted_password

from draftly import providers

SECRET = ("Draftly Secret", "ai")
FIELD = "api_key"
ROLES = ("System Manager", "Draftly Manager")


class DraftlySettings(Document):
	pass


def stored_api_key():
	"""Server-side use only. Never whitelist this."""
	return get_decrypted_password(*SECRET, FIELD, raise_exception=False)


def stored_choice():
	"""(provider, model) for the saved key. Keys saved before providers existed are OpenRouter keys."""
	get = frappe.db.get_single_value
	return get("Draftly Settings", "ai_provider") or providers.DEFAULT, get("Draftly Settings", "ai_model")


def _set(field, value):
	frappe.db.set_single_value("Draftly Settings", field, value)


def _set_status(text):
	frappe.db.set_single_value("Draftly Settings", "ai_key_status", text)


@frappe.whitelist(methods=["POST"])
def set_api_key(api_key, provider):
	frappe.only_for(ROLES)
	if provider not in providers.PROVIDERS:
		frappe.throw(_("Choose a provider from the list."))
	api_key = (api_key or "").strip()
	# Messages never include what was typed.
	if len(api_key) < 20 or len(api_key) > 500 or any(c.isspace() for c in api_key) or set(api_key) == {"*"}:
		frappe.throw(_("That does not look like an API key. Copy the whole key and try again."))
	try:
		status = providers.check_key(provider, api_key)
	except requests.RequestException:
		frappe.throw(_("Could not reach {0}. The key was not saved.").format(provider))
	if status != 200:
		frappe.throw(_("{0} did not accept this key (error {1}). It was not saved.").format(provider, status))
	set_encrypted_password(*SECRET, api_key, FIELD)
	_set("ai_provider", provider)
	_set("ai_model", providers.DEFAULT_MODELS.get(provider, ""))
	_set_status(
		_("Key set by {0} on {1}").format(
			frappe.utils.get_fullname(), frappe.utils.format_datetime(frappe.utils.now_datetime())
		)
	)


@frappe.whitelist(methods=["POST"])
def remove_api_key():
	frappe.only_for(ROLES)
	remove_encrypted_password(*SECRET, FIELD)
	_set("ai_provider", "")
	_set("ai_model", "")
	_set_status(_("No key set"))


@frappe.whitelist()
def list_models():
	frappe.only_for(ROLES)
	key = stored_api_key()
	if not key:
		frappe.throw(_("Set an API key first."))
	provider = stored_choice()[0]
	try:
		return providers.list_models(provider, key)
	except requests.RequestException:
		frappe.throw(_("Could not get the model list from {0}. Try again.").format(provider))


@frappe.whitelist(methods=["POST"])
def set_model(model):
	frappe.only_for(ROLES)
	model = (model or "").strip()
	if not re.fullmatch(r"[A-Za-z0-9._:/@-]{1,100}", model):
		frappe.throw(_("Choose a model from the list."))
	_set("ai_model", model)
