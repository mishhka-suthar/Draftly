"""Branding colours for Draftly letters: validation, logo colour extraction and resolution.

Resolution order for a letter's colours: the letter's own override, then the
Company branding, then the built-in default palette. Company defaults are never
changed by a letter override.
"""

import colorsys
import io
import re

import frappe
from frappe import _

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
	return sum((x - y) ** 2 for x, y in zip(a, b)) ** 0.5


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
		h, s, v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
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
		h, s, v = colorsys.rgb_to_hsv(*(c / 255 for c in rgb))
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
	return {"primary": _hex(primary["rgb"]), "secondary": _hex(secondary["rgb"]), "accent": _hex(accent["rgb"])}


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
			frappe.throw(_("{0}: '{1}' is not a valid colour. Use a HEX code such as #1A2A5E.").format(
				frappe.bold(doc.meta.get_label(fieldname)), frappe.utils.escape_html(str(value))[:20]))
		doc.set(fieldname, clean)


# ---------------------------------------------------------------------------
# Layout families and validated design parameters
# ---------------------------------------------------------------------------
# A theme is never free-form markup. It is a layout family (fixed, version-controlled
# template) plus parameters drawn from the vocabularies below. Anything outside a
# vocabulary is replaced by the family's default, so stored or AI-supplied values
# can never inject HTML, CSS or script.

LAYOUTS = ("classic", "minimal", "modern", "elegant")

FONT_PAIRS = {  # name -> (heading stack, body stack); only self-hosted fonts are offered
	"sans": ("'Inter', Arial, sans-serif", "'Inter', Arial, sans-serif"),
	"serif_sans": ("'Cormorant Garamond', Georgia, serif", "'Inter', Arial, sans-serif"),
	"serif": ("'Cormorant Garamond', Georgia, serif", "'Cormorant Garamond', Georgia, serif"),
}
VOCAB = {
	"font_pair": tuple(FONT_PAIRS),
	"density": ("compact", "normal", "airy"),
	"rule": ("thin", "medium", "bold"),
	"ornament": ("none", "line", "square", "diamond"),
	"closing_strip": ("off", "on"),
}
DENSITY = {  # body size (pt), line height, side margin (mm), paragraph gap (mm)
	"compact": (10, 1.55, 18, 2.6),
	"normal": (10.5, 1.65, 20, 3.0),
	"airy": (10.5, 1.85, 24, 3.8),
}
RULE_MM = {"thin": 0.35, "medium": 0.7, "bold": 1.3}

PRESETS = {
	"minimal": {"font_pair": "sans", "density": "normal", "rule": "thin", "ornament": "none", "closing_strip": "off"},
	"modern": {"font_pair": "sans", "density": "normal", "rule": "bold", "ornament": "square", "closing_strip": "on"},
	"elegant": {"font_pair": "serif_sans", "density": "airy", "rule": "thin", "ornament": "diamond", "closing_strip": "off"},
	"classic": {},
}


def _mix(hex_colour, white_pct):
	"""Blend a #RRGGBB colour with white; used for soft tinted backgrounds."""
	rgb = [int(hex_colour[i : i + 2], 16) for i in (1, 3, 5)]
	return _hex(tuple(round(c + (255 - c) * white_pct / 100) for c in rgb))


def resolve_theme(layout, params=None, colours=None):
	"""Validate a layout name and parameters, returning the dict the print templates read."""
	layout = layout if layout in LAYOUTS else "classic"
	params = params if isinstance(params, dict) else {}
	clean = dict(PRESETS[layout])
	for key, allowed in VOCAB.items():
		if key in clean and params.get(key) in allowed:
			clean[key] = params[key]
	colours = colours or dict(DEFAULT_PALETTE)
	theme = {"layout": layout, "params": clean, "c": colours,
	         "tint": _mix(colours["primary"], 94), "tint2": _mix(colours["accent"], 80)}
	if layout != "classic":
		heading, body = FONT_PAIRS[clean["font_pair"]]
		size, leading, side, gap = DENSITY[clean["density"]]
		theme.update(
			font_heading=heading, font_body=body, size=size, leading=leading, side=side, gap=gap,
			rule_mm=RULE_MM[clean["rule"]],
		)
	return theme


def draftly_theme(doc):
	"""Jinja helper. Phase 2: the layout comes from the 'draftly_layout' request parameter
	(used by previews and tests); without it every letter keeps the Classic design."""
	layout = frappe.form_dict.get("draftly_layout") or "classic"
	colours = get_brand_colours(doc.get("company"), doc)
	return resolve_theme(layout, None, colours)


def draftly_view(doc):
	"""Company, recipient and signatory details for the non-Classic layouts."""
	company = doc.get("company") or frappe.db.get_default("company")
	co = (
		frappe.db.get_value("Company", company, ["company_logo", "website", "phone_no", "company_description"], as_dict=True)
		if company
		else None
	) or {}
	link = frappe.get_all(
		"Dynamic Link",
		filters={"link_doctype": "Company", "link_name": company, "parenttype": "Address"},
		fields=["parent"],
		limit=1,
	) if company else []
	addr = (
		frappe.db.get_value("Address", link[0].parent, ["address_line1", "address_line2", "city", "state", "pincode"], as_dict=True)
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
		signatory_name=e(doc.get("signatory_name") or ""),
		signatory_title=e("" if doc.get("hide_signatory") else (doc.get("signatory_designation") or "Authorised Signatory")),
	)
