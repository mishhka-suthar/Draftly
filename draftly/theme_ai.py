"""AI-assisted design options. Privacy: only brand colours, the letter type name and fixed style
words are sent. Never letter content, employee data or the logo. The AI returns parameter values
from fixed lists; everything is validated and anything else is discarded. Any failure falls back to
built-in presets, so printing never depends on the AI service."""

import hashlib
import json
import random
import re

import frappe
from frappe import _

from draftly import ai
from draftly.themes import (
	DEFAULT_PALETTE,
	PRESETS,
	VOCAB,
	get_brand_colours,
	normalise_hex,
	resolve_theme,
)

FAMILIES = ("minimal", "modern", "elegant")
LABELS = {
	"minimal": "Minimal & Professional",
	"modern": "Modern & Contemporary",
	"elegant": "Elegant & Premium",
}
BRIEF = {
	"minimal": "editorial two-column page, Inter type, hairline footer; keep it calm and highly readable",
	"modern": "rounded colour-block header and cards, Manrope type, brand-coloured footer band",
	"elegant": "centred letterhead with ornament rules, Playfair and Lora serif type, ornamental footer",
}
CACHE_DAYS = 7
HOURLY_LIMIT = 10  # AI calls per user per hour
DAILY_SITE_LIMIT = 200  # AI calls per day for the whole site
CACHE_VERSION = "2"


def _system():
	opts = "; ".join(f"{k}: {'|'.join(v)}" for k, v in VOCAB.items() if k not in ("font", "style"))
	return (
		"You choose print design settings for HR letters. Reply with ONLY a JSON object with keys "
		'"minimal", "modern", "elegant". Each value is an object using exactly these keys and only these '
		f"allowed values ({opts}). Make the three clearly different from each other and suited to the "
		"brand colours and letter type. Prefer readable, conventional choices for formal letters. "
		"Briefs: " + "; ".join(f"{k}: {v}" for k, v in BRIEF.items()) + "."
	)


def _fallback():
	return {k: dict(PRESETS[k]) for k in FAMILIES}


def _parse(text):
	m = re.search(r"\{.*\}", text or "", re.S)
	if not m:
		raise ValueError("no JSON in AI reply")
	data = json.loads(m.group(0))
	if not isinstance(data, dict) or not any(isinstance(data.get(f), dict) for f in FAMILIES):
		raise ValueError("AI reply has no design objects")
	out = {}
	for fam in FAMILIES:
		raw = data.get(fam) if isinstance(data, dict) else None
		out[fam] = resolve_theme(fam, raw if isinstance(raw, dict) else None)["params"]
	return out


def _vary(configs, previous):
	"""Spacing and line weight barely show in a thumbnail, so give each new suggestion a style, font
	and ornament that differ from the ones on screen (style and font also differ between the three)."""
	used = {"style": set(), "font": set()}
	for fam in FAMILIES:
		old = previous.get(fam) or {}
		for key in ("style", "font", "ornament"):
			choices = [v for v in VOCAB[key] if v not in (old.get(key), configs[fam].get(key))]
			if key in used:
				choices = [v for v in choices if v != "default" and v not in used[key]]
			configs[fam][key] = random.choice(choices)
			if key in used:
				used[key].add(configs[fam][key])
	return configs


def _rate_ok():
	key = f"draftly_theme_ai:{frappe.session.user}"
	cache = frappe.cache()
	n = int(cache.get_value(key) or 0)
	site_key = f"draftly_theme_ai_day:{frappe.utils.today()}"
	site_n = int(cache.get_value(site_key) or 0)
	if n >= HOURLY_LIMIT or site_n >= DAILY_SITE_LIMIT:
		return False
	cache.set_value(key, n + 1, expires_in_sec=3600)
	cache.set_value(site_key, site_n + 1, expires_in_sec=86400)
	return True


@frappe.whitelist()
def design_options(company=None, letter_type=None, refresh=0, previous=None):
	"""Three validated design configurations (Minimal, Modern, Elegant) for a company and letter type."""
	frappe.only_for(["System Manager", "Draftly Manager", "Draftly Approver", "Draftly User"])
	company = company or frappe.db.get_default("company")
	if company:
		frappe.has_permission("Company", "read", company, throw=True)
	colours = get_brand_colours(company)
	letter_type = (letter_type or "")[:60]
	digest = hashlib.sha256(
		json.dumps([colours, letter_type, ai.service()[0], ai.service()[2], CACHE_VERSION], sort_keys=True).encode()
	).hexdigest()[:24]
	key = f"draftly_theme_opts:{digest}"
	cache = frappe.cache()
	source, configs = "cache", None
	previous = frappe.parse_json(previous) if previous else {}
	if not isinstance(previous, dict):
		previous = {}
	previous = {f: resolve_theme(f, previous.get(f))["params"] for f in FAMILIES if isinstance(previous.get(f), dict)}
	if not int(refresh or 0):
		configs = cache.get_value(key)
	if not configs:
		try:
			if not _rate_ok():
				raise RuntimeError("hourly limit reached")
			user = (
				f"Brand colours: primary {colours['primary']}, secondary {colours['secondary']}, "
				f"accent {colours['accent']}. Letter type: {letter_type or 'general HR letter'}."
			)
			if previous:
				user += " Suggest settings clearly different from these: " + json.dumps(previous)
			configs = _parse(ai.chat(_system(), user, max_tokens=1500))
			source = "ai"
			if int(refresh or 0):
				configs = _vary(configs, previous)
			cache.set_value(key, configs, expires_in_sec=CACHE_DAYS * 86400)
		except Exception as e:
			frappe.log_error(
				title="Draftly theme AI fallback", message=type(e).__name__ + ": " + str(e)[:200]
			)
			configs, source = _fallback(), "preset"
			if int(refresh or 0):
				configs = _vary(configs, previous)
	return {
		"source": source,
		"colours": colours,
		"options": [{"key": f, "label": LABELS[f], "layout": f, "params": configs[f]} for f in FAMILIES],
	}


@frappe.whitelist()
def suggest_palette(style=""):
	"""For companies without branding: AI proposes three colours. Only the style words are sent."""
	frappe.only_for(["System Manager", "Draftly Manager"])
	style = re.sub(r"[^A-Za-z ,\-]", "", style or "")[:80] or "professional"
	try:
		if not _rate_ok():
			raise RuntimeError("hourly limit reached")
		text = ai.chat(
			'Reply with ONLY JSON {"primary":"#RRGGBB","secondary":"#RRGGBB","accent":"#RRGGBB"}: a restrained, '
			"print-friendly palette for formal HR letters. Primary must be dark enough for text on white.",
			f"Style: {style}",
			max_tokens=800,
		)
		m = re.search(r"\{.*\}", text, re.S)
		data = json.loads(m.group(0))
		pal = {k: normalise_hex(data.get(k)) for k in ("primary", "secondary", "accent")}
		if not all(pal.values()):
			raise ValueError("bad palette")
		r, g, b = (int(pal["primary"][i : i + 2], 16) for i in (1, 3, 5))
		if 0.299 * r + 0.587 * g + 0.114 * b > 140:
			raise ValueError("primary too light")
		return {"source": "ai", **pal}
	except Exception as e:
		frappe.log_error(title="Draftly palette AI fallback", message=type(e).__name__ + ": " + str(e)[:200])
		return {"source": "default", **DEFAULT_PALETTE}
