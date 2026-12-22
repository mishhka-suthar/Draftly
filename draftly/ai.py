import json
import re

import frappe
import requests
from frappe import _
from frappe.utils.html_utils import sanitize_html

# ---- Put your key here (do not commit it) -------------------------------
AI_API_KEY = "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"
MODEL = "deepseek/deepseek-v4-flash-0731"  # OpenRouter model id
API_URL = "https://openrouter.ai/api/v1/chat/completions"
# --------------------------------------------------------------------------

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
	if not AI_API_KEY:
		frappe.throw(_("AI key is not set. Add it to AI_API_KEY in draftly/ai.py."))
	prompt = (prompt or "").strip()
	if not prompt:
		frappe.throw(_("Describe the letter you want."))
	count = max(1, min(int(count or 3), 5))

	r = requests.post(
		API_URL,
		headers={"Authorization": f"Bearer {AI_API_KEY}", "content-type": "application/json"},
		json={
			"model": MODEL,
			"max_tokens": 3000,
			"messages": [
				{"role": "system", "content": SYSTEM},
				{"role": "user", "content": f"Write {count} different drafts for: {prompt[:2000]}"},
			],
		},
		timeout=90,
	)
	if r.status_code != 200:
		frappe.log_error(title="Draftly AI error", message=r.text[:2000])
		frappe.throw(_("The AI service returned an error ({0}).").format(r.status_code))
	text = (r.json().get("choices") or [{}])[0].get("message", {}).get("content") or ""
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
	if not AI_API_KEY:
		raise RuntimeError("AI key not set")
	r = requests.post(
		API_URL,
		headers={"Authorization": f"Bearer {AI_API_KEY}", "content-type": "application/json"},
		json={
			"model": MODEL,
			"max_tokens": max_tokens,
			"messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
		},
		timeout=timeout,
	)
	if r.status_code != 200:
		raise RuntimeError(f"AI service error {r.status_code}")
	return (r.json().get("choices") or [{}])[0].get("message", {}).get("content") or ""
