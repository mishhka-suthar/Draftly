import frappe

from draftly.draftly.rendering import EMPTY_PLACEHOLDER, render


@frappe.whitelist()
def render_letter_content_from_fields(template, doc):
	"""Render a template from the Letter form's current values."""
	doc = frappe.parse_json(doc) if isinstance(doc, str) else doc
	return render(template, doc or {})
