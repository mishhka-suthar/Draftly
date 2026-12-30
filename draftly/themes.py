"""Branding colours for Draftly letters: validation, logo colour extraction and resolution.

Resolution order for a letter's colours: the letter's own override, then the
Company branding, then the built-in default palette. Company defaults are never
changed by a letter override.
"""

import colorsys
import io
import json
import re

import frappe
from frappe import _
from frappe.rate_limiter import rate_limit

HEX_RE = re.compile(r"^#[0-9a-fA-F]{6}$")
KEYS = ("primary", "secondary", "accent")
COMPANY_FIELDS = {k: f"draftly_{k}_colour" for k in KEYS}
LETTER_FIELDS = {k: f"override_{k}_colour" for k in KEYS}

# The colours the shipped letter design already uses.
DEFAULT_PALETTE = {"primary": "#101A3D", "secondary": "#1A2A5E", "accent": "#C99A3D"}

MAX_LOGO_BYTES = 5 * 1024 * 1024


def normalise_hex(value):
	"""Return '#RRGGBB' (upper case) for a valid 6-digit hex, accepting a missing '#'; else None."""
	value = (value or "").strip()
	if value and not value.startswith("#"):
		value = "#" + value
	return value.upper() if HEX_RE.match(value) else None


def get_brand_colours(company=None, letter=None):
	"""Resolve primary/secondary/accent for a letter (a Letter doc or dict) and/or company."""
	letter = letter or {}
	company = company or (letter.get("company") if hasattr(letter, "get") else None)
	company = company or frappe.defaults.get_global_default("company")
	row = {}
	if company and frappe.db.exists("Company", company):
		row = frappe.db.get_value("Company", company, list(COMPANY_FIELDS.values()), as_dict=True) or {}
	out = {}
	for key in KEYS:
		out[key] = (
			normalise_hex(letter.get(LETTER_FIELDS[key]))
			or normalise_hex(row.get(COMPANY_FIELDS[key]))
			or DEFAULT_PALETTE[key]
		)
	return out


def _hex(rgb):
	return "#{:02X}{:02X}{:02X}".format(*rgb)


def _distance(a, b):
	return sum((x - y) ** 2 for x, y in zip(a, b, strict=True)) ** 0.5


def extract_palette(image_bytes):
	"""Pick primary, secondary and accent colours from a logo, locally (no external service)."""
	from PIL import Image

	img = Image.open(io.BytesIO(image_bytes))
	img.load()
	img = img.convert("RGBA")
	img.thumbnail((160, 160))

	# keep opaque pixels that are neither near-white nor near-black/grey
	pixels = []
	for r, g, b, a in img.getdata():
		if a < 200:
			continue
		_h, s, v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
		if v > 0.94 and s < 0.12:  # background white
			continue
		pixels.append((r, g, b))
	if not pixels:
		return None

	# quantise to a small palette, rank by frequency and by usefulness (saturated colours first)
	small = Image.new("RGB", (len(pixels), 1))
	small.putdata(pixels)
	q = small.quantize(colors=8, method=Image.Quantize.MEDIANCUT)
	pal = q.getpalette()[:24]
	counts = sorted(q.getcolors(), reverse=True)  # (count, index)
	cands = []
	for count, idx in counts:
		rgb = tuple(pal[idx * 3 : idx * 3 + 3])
		_h, s, v = colorsys.rgb_to_hsv(*(c / 255 for c in rgb))
		cands.append({"rgb": rgb, "count": count, "s": s, "v": v})

	chosen = []
	for c in sorted(cands, key=lambda c: c["count"] * (0.4 + c["s"]), reverse=True):
		if all(_distance(c["rgb"], k["rgb"]) > 60 for k in chosen):
			chosen.append(c)
		if len(chosen) == 3:
			break

	# primary: darkest strong colour (good for text and headings); accent: most saturated of the rest
	chosen.sort(key=lambda c: c["v"])
	primary = chosen[0]
	rest = sorted(chosen[1:], key=lambda c: c["s"], reverse=True)
	accent = rest[0] if rest else primary
	secondary = rest[1] if len(rest) > 1 else primary
	return {
		"primary": _hex(primary["rgb"]),
		"secondary": _hex(secondary["rgb"]),
		"accent": _hex(accent["rgb"]),
	}


def _logo_bytes(company):
	url = frappe.db.get_value("Company", company, "company_logo")
	if not url:
		frappe.throw(_("This company has no logo. Upload one first, or choose the colours by hand."))
	file_doc = frappe.get_doc("File", {"file_url": url})
	content = file_doc.get_content()
	if isinstance(content, str):
		content = content.encode()
	if len(content) > MAX_LOGO_BYTES:
		frappe.throw(_("The logo is too large to read (limit 5 MB)."))
	return content


@frappe.whitelist()
def extract_logo_colours(company):
	"""Suggest colours from the company logo. Nothing is saved; the form shows them for the user to accept."""
	frappe.has_permission("Company", "write", doc=company, throw=True)
	try:
		palette = extract_palette(_logo_bytes(company))
	except frappe.ValidationError:
		raise
	except Exception:
		frappe.log_error(title="Draftly: logo colour extraction failed")
		frappe.throw(_("Could not read colours from this logo. Pick the colours by hand."))
	if not palette:
		frappe.throw(_("The logo has no usable colours (it looks blank, white or transparent)."))
	return palette


@frappe.whitelist()
def get_letter_colours(company=None, letter=None):
	"""Colours currently in force for a letter, for the form to show as the starting point."""
	letter = frappe.parse_json(letter) if isinstance(letter, str) else (letter or {})
	return get_brand_colours(company, letter)


def validate_brand_colours(doc, method=None):
	"""Company/Letter validate hook: store only valid #RRGGBB colours."""
	fields = COMPANY_FIELDS if doc.doctype == "Company" else LETTER_FIELDS
	for fieldname in fields.values():
		value = doc.get(fieldname)
		if not value:
			continue
		clean = normalise_hex(value)
		if not clean:
			frappe.throw(
				_("{0}: '{1}' is not a valid colour. Use a HEX code such as #1A2A5E.").format(
					frappe.bold(doc.meta.get_label(fieldname)), frappe.utils.escape_html(str(value))[:20]
				)
			)
		doc.set(fieldname, clean)


# ---------------------------------------------------------------------------
# Layout families and validated design parameters
# ---------------------------------------------------------------------------
# A theme is never free-form markup. It is a layout family (fixed, version-controlled
# template) plus parameters drawn from the vocabularies below. Anything outside a
# vocabulary is replaced by the family's default, so stored or AI-supplied values
# can never inject HTML, CSS or script.

LAYOUTS = ("classic", "minimal", "modern", "elegant")

# Each family has its own typography, chosen for that design; the AI/editor only picks the
# options below, so there is no way to inject fonts, CSS or markup.
FAMILY_FONTS = {
	"minimal": {
		"heading": "'Inter', Arial, sans-serif",
		"body": "'Inter', Arial, sans-serif",
		"label": "'Inter', Arial, sans-serif",
	},
	"modern": {
		"heading": "'Manrope', Arial, sans-serif",
		"body": "'Manrope', Arial, sans-serif",
		"label": "'Manrope', Arial, sans-serif",
	},
	"elegant": {
		"heading": "'Playfair Display', Georgia, serif",
		"body": "'Lora', Georgia, serif",
		"label": "'Cormorant Garamond', Georgia, serif",
	},
}
# Fonts a custom design may pick. All are shipped with the app, so preview and PDF match.
# key: (label shown to users, heading, body, label)
_SANS, _SERIF = "Arial, sans-serif", "Georgia, serif"
FONT_CHOICES = {
	"default": ("Layout default", None, None, None),
	"inter": ("Inter (clean sans)", "Inter", "Inter", "Inter"),
	"manrope": ("Manrope (modern sans)", "Manrope", "Manrope", "Manrope"),
	"lora": ("Lora (classic serif)", "Lora", "Lora", "Lora"),
	"cormorant": ("Cormorant Garamond (refined serif)", "Cormorant Garamond", "Cormorant Garamond", "Cormorant Garamond"),
	"playfair": ("Playfair + Lora (elegant)", "Playfair Display", "Lora", "Cormorant Garamond"),
	"editorial": ("Playfair + Inter (editorial)", "Playfair Display", "Inter", "Inter"),
}
_SERIFS = ("Lora", "Cormorant Garamond", "Playfair Display")


def _stack(family):
	return f"'{family}', {_SERIF if family in _SERIFS else _SANS}"


VOCAB = {
	"font": tuple(FONT_CHOICES),
	"style": ("default", "accent", "soft", "solid", "outline"),
	"density": ("compact", "normal", "airy"),
	"rule": ("thin", "medium", "bold"),
	"ornament": ("none", "line", "square", "diamond"),
	"closing_strip": ("off", "on"),  # contact details in the page footer
	"text_size": ("small", "normal", "large"),
	"margins": ("narrow", "normal", "wide"),
	"logo": ("show", "hide"),
}
TEXT_SIZE_PT = {"small": -0.6, "normal": 0, "large": 0.6}
MARGIN_MM = {"narrow": -4, "normal": 0, "wide": 5}  # added to a layout's side margins
DENSITY = {  # body size (pt), line height, paragraph gap (mm)
	"compact": (9.6, 1.5, 2.2),
	"normal": (10, 1.6, 2.8),
	"airy": (10.2, 1.72, 3.4),
}
RULE_MM = {"thin": 0.35, "medium": 0.7, "bold": 1.2}

PRESETS = {
	"minimal": {
		"font": "default",
		"style": "default",
		"density": "normal",
		"rule": "medium",
		"ornament": "line",
		"closing_strip": "on",
		"text_size": "normal",
		"margins": "normal",
		"logo": "show",
	},
	"modern": {
		"font": "default",
		"style": "default",
		"density": "normal",
		"rule": "bold",
		"ornament": "square",
		"closing_strip": "on",
		"text_size": "normal",
		"margins": "normal",
		"logo": "show",
	},
	"elegant": {
		"font": "default",
		"style": "default",
		"density": "normal",
		"rule": "thin",
		"ornament": "diamond",
		"closing_strip": "on",
		"text_size": "normal",
		"margins": "normal",
		"logo": "show",
	},
	"classic": {},
}


def _mix(hex_colour, white_pct):
	"""Blend a #RRGGBB colour with white; used for soft tinted backgrounds."""
	rgb = [int(hex_colour[i : i + 2], 16) for i in (1, 3, 5)]
	return _hex(tuple(round(c + (255 - c) * white_pct / 100) for c in rgb))


def _lum(hex_colour):
	def ch(v):
		v /= 255
		return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4

	r, g, b = (ch(int(hex_colour[i : i + 2], 16)) for i in (1, 3, 5))
	return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _contrast_white(hex_colour):
	return 1.05 / (_lum(hex_colour) + 0.05)


def _legible(hex_colour, ratio=4.5):
	"""Darken a colour until white text on it (or it as text on white) reaches the contrast ratio."""
	rgb = [int(hex_colour[i : i + 2], 16) for i in (1, 3, 5)]
	for _attempt in range(40):
		cur = _hex(tuple(rgb))
		if _contrast_white(cur) >= ratio:
			return cur
		rgb = [round(c * 0.92) for c in rgb]
	return _hex(tuple(rgb))


def resolve_theme(layout, params=None, colours=None):
	"""Validate a layout name and parameters, returning the dict the print templates read.
	Brand colours are adjusted for readability: `ink` and `fill` are guaranteed to carry white
	text / sit on white at WCAG AA contrast, `accent_ink` is the accent usable as small text."""
	layout = layout if layout in LAYOUTS else "classic"
	params = params if isinstance(params, dict) else {}
	clean = dict(PRESETS[layout])
	for key, allowed in VOCAB.items():
		if key in clean and params.get(key) in allowed:
			clean[key] = params[key]
	colours = dict(colours or DEFAULT_PALETTE)
	if layout != "classic" and isinstance(params.get("colours"), dict):  # custom designs may set their own
		own = {k: normalise_hex(params["colours"].get(k)) for k in ("primary", "secondary", "accent")}
		if all(own.values()):
			colours.update(own)
			clean["colours"] = own
	if clean.get("style") == "accent":  # the accent colour leads and the primary becomes the accent
		colours["primary"], colours["accent"] = colours["accent"], colours["primary"]
	colours["ink"] = _legible(colours["primary"], 7)
	colours["fill"] = _legible(colours["primary"], 4.5)
	colours["accent_ink"] = _legible(colours["accent"], 4.5)
	theme = {
		"layout": layout,
		"params": clean,
		"c": colours,
		"tint": _mix(colours["fill"], 94),
		"tint2": _mix(colours["accent"], 80),
		"tint3": _mix(colours["fill"], 88),
	}
	if layout != "classic":
		fonts = FAMILY_FONTS[layout]
		if clean["font"] != "default":
			_name, *families = FONT_CHOICES[clean["font"]]
			fonts = dict(zip(("heading", "body", "label"), map(_stack, families), strict=True))
		size, leading, gap = DENSITY[clean["density"]]
		size += TEXT_SIZE_PT[clean["text_size"]]
		theme.update(
			mx=MARGIN_MM[clean["margins"]],
			show_logo=clean["logo"] == "show",
			font_heading=fonts["heading"],
			font_body=fonts["body"],
			font_label=fonts["label"],
			size=size,
			leading=leading,
			gap=gap,
			rule_mm=RULE_MM[clean["rule"]],
		)
	return theme


def _parse_params(raw):
	"""Design settings arrive as JSON text from a request or a stored field; never trust them."""
	if isinstance(raw, dict):
		return raw
	try:
		data = json.loads(raw) if raw else {}
	except (ValueError, TypeError):
		return {}
	return data if isinstance(data, dict) else {}


def company_default_theme(company):
	"""The company's default Letter Theme as (layout, params), or (None, None)."""
	if not company:
		return None, None
	row = frappe.db.get_value(
		"Letter Theme", {"company": company, "is_default": 1}, ["layout", "config"], as_dict=True
	)
	return (row.layout, _parse_params(row.config)) if row else (None, None)


def draftly_theme(doc):
	"""Jinja helper. Order: request parameters (previews) > the design saved on the letter >
	the company default (only for letters not yet issued) > Classic. Issued letters without a
	saved design always stay Classic, so changing a company default never alters them."""
	fd = frappe.form_dict
	if fd.get("draftly_layout"):
		layout, params = fd.get("draftly_layout"), _parse_params(fd.get("draftly_params"))
	elif doc.get("design_layout"):
		layout, params = doc.get("design_layout"), _parse_params(doc.get("design_params"))
	elif not doc.get("docstatus"):
		layout, params = company_default_theme(doc.get("company"))
	else:
		layout, params = None, None
	return resolve_theme(layout or "classic", params, get_brand_colours(doc.get("company"), doc))


def has_branding(company, letter=None):
	"""True when this letter or its company has at least one brand colour set."""
	letter = letter or {}
	row = (
		frappe.db.get_value("Company", company, list(COMPANY_FIELDS.values()), as_dict=True)
		if company
		else {}
	)
	return any(
		normalise_hex(letter.get(LETTER_FIELDS[k])) or normalise_hex((row or {}).get(COMPANY_FIELDS[k]))
		for k in KEYS
	)


@frappe.whitelist()
def get_design_dialog_data(letter):
	doc = frappe.get_doc("Letter", letter)
	doc.check_permission("read")
	company = doc.company or frappe.db.get_default("company")
	custom = frappe.get_all(
		"Letter Theme",
		filters={"company": company},
		fields=["name", "theme_name", "layout", "config"],
		order_by="theme_name",
	)
	for c in custom:
		c["params"] = resolve_theme(c["layout"], _parse_params(c.pop("config")))["params"]
	return {
		"company": company,
		"category": doc.get("category") or "",
		"has_branding": has_branding(company, doc),
		"colours": get_brand_colours(company, doc),
		"current": {
			"layout": doc.get("design_layout") or "",
			"params": _parse_params(doc.get("design_params")),
			"theme": doc.get("design_theme") or "",
		},
		"custom_themes": custom,
	}


@frappe.whitelist()
def set_letter_design(letter, layout, params=None, theme=None):
	"""Store the chosen print design on the letter. Only design fields change, never the content.
	The chosen values are copied (not linked) so later edits to a theme never alter this letter."""
	doc = frappe.get_doc("Letter", letter)
	doc.check_permission("write")
	if layout not in LAYOUTS:
		frappe.throw(_("Unknown design."))
	clean = resolve_theme(layout, _parse_params(params))["params"]
	if theme and not frappe.db.exists("Letter Theme", theme):
		theme = None
	doc.db_set(
		{"design_layout": layout, "design_params": json.dumps(clean), "design_theme": theme or ""},
		update_modified=False,
	)
	doc.add_comment("Info", _("Print design set to {0}.").format(layout.title()))
	return {"layout": layout, "params": clean}


@frappe.whitelist()
def set_letter_colours(letter, primary, secondary, accent):
	"""Colours for this letter only; the company's colours are not changed."""
	doc = frappe.get_doc("Letter", letter)
	doc.check_permission("write")
	vals = [normalise_hex(v) for v in (primary, secondary, accent)]
	if not all(vals):
		frappe.throw(_("Enter colours as 6-digit HEX codes, for example #101A46."))
	doc.db_set(dict(zip(LETTER_FIELDS.values(), vals, strict=True)), update_modified=False)
	return get_brand_colours(doc.company, doc)


_BLANK_P = re.compile(r"<p>(?:\s|&nbsp;|<br\s*/?>)*</p>", re.I)


def tidy_content(html):
	"""For the new layouts only: drop empty spacer paragraphs (they double the paragraph spacing
	these designs already provide). The saved letter content is never changed."""
	html = (html or "").strip()
	m = re.match(r'^<div class="ql-editor[^"]*"[^>]*>(.*)</div>$', html, re.S)
	if m:  # the editor's wrapper only carries scrolling/padding styles that these layouts override
		html = m.group(1)
	return _BLANK_P.sub("", html)


def split_tail(html):
	"""Split off the final paragraph so it can be kept on the same page as the signature."""
	html = (html or "").rstrip()
	i = html.rfind("<p")
	if i > 0 and html.endswith("</p>") and html.count("</p>", i) == 1:
		return html[:i], html[i:]
	return html, ""


def draftly_view(doc):
	"""Company, recipient and signatory details for the non-Classic layouts."""
	company = doc.get("company") or frappe.db.get_default("company")
	co = (
		frappe.db.get_value(
			"Company", company, ["company_logo", "website", "phone_no", "company_description"], as_dict=True
		)
		if company
		else None
	) or {}
	link = (
		frappe.get_all(
			"Dynamic Link",
			filters={"link_doctype": "Company", "link_name": company, "parenttype": "Address"},
			fields=["parent"],
			limit=1,
		)
		if company
		else []
	)
	addr = (
		frappe.db.get_value(
			"Address",
			link[0].parent,
			["address_line1", "address_line2", "city", "state", "pincode"],
			as_dict=True,
		)
		if link
		else None
	) or {}
	lines = [addr.get("address_line1"), addr.get("address_line2")]
	city = ", ".join(x for x in (addr.get("city"), addr.get("state")) if x)
	if city:
		city += f" - {addr['pincode']}" if addr.get("pincode") else ""
		lines.append(city)
	website = (co.get("website") or "").replace("https://", "").replace("http://", "").strip("/")
	e = lambda value: frappe.utils.escape_html(str(value)) if value else ""  # noqa: E731
	return frappe._dict(
		logo=e(co.get("company_logo")),
		company_name=e(company or ""),
		tagline=e(co.get("company_description") or ""),
		website=e(website),
		phone=e(co.get("phone_no") or ""),
		address=[e(x) for x in lines if x],
		recipient_name=e(doc.get("employee_name") or doc.get("title") or ""),
		recipient_sub=e(doc.get("designation") or ""),
		date=frappe.utils.formatdate(doc.get("creation"), "dd MMMM yyyy"),
		subject=e(doc.get("subject") or ""),
		ref=e(doc.get("name") or ""),
		content_head=split_tail(tidy_content(doc.get("content")))[0],
		content_tail=split_tail(tidy_content(doc.get("content")))[1],
		signatory_name=e(doc.get("signatory_name") or ""),
		signatory_title=e(
			"" if doc.get("hide_signatory") else (doc.get("signatory_designation") or "Authorised Signatory")
		),
	)


@frappe.whitelist()
def save_custom_theme(company, theme_name, layout, params=None, make_default=0):
	"""Save a reusable Custom design for a company. Restricted to Draftly Manager / System Manager."""
	frappe.only_for(("System Manager", "Draftly Manager"))
	theme_name = (theme_name or "").strip()[:80]
	if not theme_name:
		frappe.throw(_("Give the theme a name."))
	if not frappe.db.exists("Company", company):
		frappe.throw(_("Company {0} does not exist.").format(company))
	if frappe.db.exists("Letter Theme", {"company": company, "theme_name": theme_name}):
		frappe.throw(_("A theme named {0} already exists for this company.").format(theme_name))
	doc = frappe.get_doc(
		{
			"doctype": "Letter Theme",
			"theme_name": theme_name,
			"company": company,
			"theme_type": "Custom",
			"layout": layout,
			"config": json.dumps(_parse_params(params)),
			"is_default": 1 if int(make_default or 0) else 0,
		}
	).insert()
	return {
		"name": doc.name,
		"theme_name": doc.theme_name,
		"layout": doc.layout,
		"params": json.loads(doc.config),
	}


PREVIEW_TTL = 600  # seconds a rendered preview PDF is reused


def _preview_bytes(letter, layout, params):
	"""(cache key, PDF bytes) for a design preview, rendered once and reused for PREVIEW_TTL."""
	import hashlib

	from frappe.utils.print_format import validate_print_permission

	doc = frappe.get_doc("Letter", letter)
	validate_print_permission(doc)
	layout = layout if layout in LAYOUTS else "classic"
	theme = resolve_theme(layout, _parse_params(params), get_brand_colours(doc.get("company"), doc))
	company_mod = frappe.db.get_value("Company", doc.get("company"), "modified") if doc.get("company") else ""
	raw = json.dumps(
		[
			doc.name,
			str(doc.modified),
			str(company_mod),
			layout,
			theme["params"],
			theme["c"],
			doc.get("signatory"),
			doc.get("hide_signatory"),
		],
		sort_keys=True,
		default=str,
	)
	key = "draftly_preview:" + hashlib.sha256(raw.encode()).hexdigest()
	pdf = frappe.cache().get_value(key)
	if not pdf:
		prev = (frappe.form_dict.get("draftly_layout"), frappe.form_dict.get("draftly_params"))
		frappe.form_dict.update({"draftly_layout": layout, "draftly_params": json.dumps(theme["params"])})
		try:
			pdf = frappe.get_print(
				"Letter", doc.name, "Letter Print Format", doc=doc, as_pdf=True, no_letterhead=1
			)
		finally:
			for k, v in zip(("draftly_layout", "draftly_params"), prev, strict=True):
				frappe.form_dict.pop(k, None) if v is None else frappe.form_dict.update({k: v})
		frappe.cache().set_value(key, pdf, expires_in_sec=PREVIEW_TTL)
	return key, pdf


@frappe.whitelist()
@rate_limit(limit=90, seconds=60)
def preview_pdf(letter, layout, params=None):
	"""PDF used by the design dialog. Same rendering as the print URL, cached briefly so reopening
	the dialog or re-selecting a design is instant. The cache key covers everything that changes
	the output, so a changed logo, colour or setting never serves a stale preview."""
	_, pdf = _preview_bytes(letter, layout, params)
	frappe.local.response.filename = "preview.pdf"
	frappe.local.response.filecontent = pdf
	frappe.local.response.type = "pdf"


@frappe.whitelist()
@rate_limit(limit=90, seconds=60)
def preview_image(letter, layout, params=None):
	"""First page of the same preview PDF as a PNG, for the thumbnails. It needs PyMuPDF (already
	present on this bench); without it this fails and the dialog falls back to the PDF frame."""
	try:
		import fitz
	except ImportError:
		frappe.throw(_("Image previews are not available on this server."))
	key, pdf = _preview_bytes(letter, layout, params)
	png = frappe.cache().get_value(key + ":png")
	if not png:
		page = fitz.open(stream=pdf, filetype="pdf")[0]
		png = page.get_pixmap(dpi=110).tobytes("png")
		frappe.cache().set_value(key + ":png", png, expires_in_sec=PREVIEW_TTL)
	frappe.local.response.filename = "preview.png"
	frappe.local.response.filecontent = png
	frappe.local.response.type = "download"
	frappe.local.response.display_content_as = "inline"
