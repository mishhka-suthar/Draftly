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
	def validate(self):
		if self.ai_provider and self.ai_provider not in providers.PROVIDERS:
			frappe.throw(_("Choose a provider from the list."))
		if self.ai_model and not re.fullmatch(r"[A-Za-z0-9._:/@-]{1,100}", self.ai_model):
			frappe.throw(_("Choose a model from the list."))
		before = self.get_doc_before_save()
		if not before or before.ai_provider != self.ai_provider:
			# a model belongs to its provider
			if not before or before.ai_model == self.ai_model:
				self.ai_model = ""
			self.ai_key_status = key_status(self.ai_provider)


def key_field(provider):
	"""One secret per provider, so a key is only ever sent to the company it belongs to."""
	return f"{FIELD}:{provider}"


def key_status(provider):
	if not provider:
		return _("No key set")
	if stored_api_key(provider):
		return _("A key is saved for {0}").format(provider)
	return _("No key set for {0}").format(provider)


def stored_api_key(provider):
	"""Server-side use only. Never whitelist this."""
	return get_decrypted_password(*SECRET, key_field(provider), raise_exception=False)


def stored_choice():
	"""(provider, model) chosen in Draftly Settings."""
	get = frappe.db.get_single_value
	return get("Draftly Settings", "ai_provider"), get("Draftly Settings", "ai_model")


def _set(field, value):
	frappe.db.set_single_value("Draftly Settings", field, value)


@frappe.whitelist(methods=["POST"])
def set_api_key(api_key, provider):
	frappe.only_for(ROLES)
	if provider not in providers.PROVIDERS:
		frappe.throw(_("Choose a provider from the list."))
	api_key = (api_key or "").strip()
	# Messages never include what was typed.
	if len(api_key) < 20 or len(api_key) > 500 or any(c.isspace() for c in api_key) or not (api_key.isascii() and api_key.isprintable()) or set(api_key) == {"*"}:
		frappe.throw(_("That does not look like an API key. Copy the whole key and try again."))
	try:
		status = providers.check_key(provider, api_key)
	except requests.RequestException:
		frappe.throw(_("Could not reach {0}. The key was not saved.").format(provider))
	if status != 200:
		frappe.throw(_("{0} did not accept this key (error {1}). It was not saved.").format(provider, status))
	set_encrypted_password(*SECRET, api_key, key_field(provider))
	if frappe.db.get_single_value("Draftly Settings", "ai_provider") != provider:
		_set("ai_model", "")
	_set("ai_provider", provider)
	_set(
		"ai_key_status",
		_("Key set by {0} on {1}").format(
			frappe.utils.get_fullname(), frappe.utils.format_datetime(frappe.utils.now_datetime())
		)
	)


@frappe.whitelist(methods=["POST"])
def remove_api_key(provider):
	frappe.only_for(ROLES)
	if provider not in providers.PROVIDERS:
		frappe.throw(_("Choose a provider from the list."))
	remove_encrypted_password(*SECRET, key_field(provider))
	if stored_choice()[0] == provider:
		_set("ai_key_status", key_status(provider))


@frappe.whitelist()
def list_models(provider):
	frappe.only_for(ROLES)
	if provider not in providers.PROVIDERS:
		frappe.throw(_("Choose a provider from the list."))
	key = stored_api_key(provider)
	if not key:
		return {"has_key": False, "models": []}
	try:
		return {"has_key": True, "models": providers.list_models(provider, key)}
	except requests.RequestException:
		frappe.throw(_("Could not get the model list from {0}. Try again.").format(provider))


@frappe.whitelist(methods=["POST"])
def test_connection(provider, model):
	"""Sends a tiny request, to prove the saved key can use this model."""
	frappe.only_for(ROLES)
	if provider not in providers.PROVIDERS:
		frappe.throw(_("Choose a provider from the list."))
	if not re.fullmatch(r"[A-Za-z0-9._:/@-]{1,100}", model or ""):
		frappe.throw(_("Choose a model from the list."))
	key = stored_api_key(provider)
	if not key:
		frappe.throw(_("No key set for {0}").format(provider))
	try:
		# room for models that think before they answer
		status, _text, error = providers.complete(provider, key, model, "Reply with one word.", "Say OK.", 500, 30)
	except requests.RequestException:
		frappe.throw(_("Could not reach {0}. Try again.").format(provider))
	if status != 200:
		frappe.log_error(title="Draftly AI connection test", message=error)
		hint = {
			401: _("The API key was rejected."),
			402: _("The account has no credit."),
			403: _("This key is not allowed to use this model."),
			404: _("This model is not available to this key."),
			429: _("Too many requests, or no credit left."),
		}.get(status, _("See the Error Log for details."))
		return {"ok": False, "message": _("{0} returned an error ({1}).").format(provider, status) + " " + hint}
	return {"ok": True, "message": _("Connected. {0} answered using {1}.").format(provider, model)}
