import json
import re

import frappe
import requests
from frappe import _
from frappe.utils.html_utils import sanitize_html

from draftly import providers

# The API key is never stored in this repo. Enter it in Draftly Settings, or set it in site config:
#   bench --site <site> set-config draftly_ai_api_key "<key>"
# A key from site config is an OpenRouter key; Draftly Settings records the provider with its key.

def api_key():
	"""The key saved in Draftly Settings, else the one in site config."""
	from draftly.draftly.doctype.draftly_settings.draftly_settings import stored_api_key

	return stored_api_key() or frappe.conf.get("draftly_ai_api_key")


def service():
	"""(provider, key, model). The provider is the one saved together with the key."""
	from draftly.draftly.doctype.draftly_settings.draftly_settings import stored_api_key, stored_choice

	if key := stored_api_key():
		provider, model = stored_choice()
	else:
		provider, model, key = providers.DEFAULT, None, frappe.conf.get("draftly_ai_api_key")
	return provider, key, model or providers.DEFAULT_MODELS.get(provider)


PLACEHOLDERS = (
	"{{ doc.employee_name }}, {{ doc.designation }}, {{ doc.department }}, {{ doc.date_of_joining }}, "
	"{{ doc.relieving_date }}, {{ doc.last_working_date }}, {{ doc.resignation_date }}, {{ doc.company }}, "
	"{{ doc.branch }}, {{ doc.reports_to }}, {{ doc.service_duration }}"
)

SYSTEM = (
	"You draft HR letter bodies for a company. Return ONLY a JSON array of objects "
	'{"title": str, "html": str}. "html" is simple HTML (<p>, <ul>, <li>, <strong>, <br>) with no letterhead, '
	"date, signature or subject: body only, starting with a salutation. Use only these Jinja placeholders for "
	"person details, never real names: " + PLACEHOLDERS + ". Do not invent legal clauses, amounts or dates; "
	"use placeholders or leave them out."
)


@frappe.whitelist()
def generate_drafts(prompt, count=3):
	"""Only the typed prompt is sent to the AI service; no employee or letter data."""
	frappe.only_for(["System Manager", "Draftly Manager"])
	provider, key, model = service()
	if not key:
		frappe.throw(_("AI key is not set. Add it in Draftly Settings."))
	if not model:
		frappe.throw(_("Choose an AI model in Draftly Settings."))
	prompt = (prompt or "").strip()
	if not prompt:
		frappe.throw(_("Describe the letter you want."))
	count = max(1, min(int(count or 3), 5))

	try:
		status, text, error = providers.complete(
			provider, key, model, SYSTEM, f"Write {count} different drafts for: {prompt[:2000]}", 3000, 90
		)
	except requests.RequestException:
		frappe.throw(_("Could not reach {0}. Try again.").format(provider))
	if status != 200:
		frappe.log_error(title="Draftly AI error", message=error)
		hint = {
			401: _("The API key was rejected. Set it again in Draftly Settings."),
			404: _("That model is not available. Choose another in Draftly Settings."),
			429: _("Too many requests or no credit left on the account."),
		}.get(status, "")
		frappe.throw(_("{0} returned an error ({1}).").format(provider, status) + " " + hint)
	m = re.search(r"\[.*\]", text, re.S)
	try:
		drafts = json.loads(m.group(0)) if m else []
	except ValueError:
		drafts = []
	drafts = [
		{"title": str(d.get("title", "Draft")), "html": sanitize_html(d.get("html", ""))}
		for d in drafts
		if isinstance(d, dict) and d.get("html")
	]
	if not drafts:
		frappe.throw(_("Could not read drafts from the AI response. Try again."))
	return drafts


def chat(system, user, max_tokens=800, timeout=45):
	"""Plain text completion for design helpers. Raises on any failure so callers can fall back.
	The key is never logged; error bodies are truncated."""
	provider, key, model = service()
	if not key or not model:
		raise RuntimeError("AI key or model not set")
	status, text, _error = providers.complete(provider, key, model, system, user, max_tokens, timeout)
	if status != 200:
		raise RuntimeError(f"AI service error {status}")
	return text
