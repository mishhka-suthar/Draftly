import os

import frappe

PRINT_FORMAT = "Letter Print Format"


def after_install():
	create_print_format()


def create_print_format():
	"""Add the shipped letter layout once. An existing format is never overwritten."""
	if frappe.db.exists("Print Format", PRINT_FORMAT):
		return
	path = os.path.join(os.path.dirname(__file__), "reference", "letter_print_format.html")
	with open(path) as f:
		html = f.read()
	frappe.get_doc(
		{
			"doctype": "Print Format",
			"name": PRINT_FORMAT,
			"doc_type": "Letter",
			"module": "Draftly",
			"standard": "No",
			"custom_format": 1,
			"print_format_type": "Jinja",
			"html": html,
			"margin_top": 0,
			"margin_bottom": 0,
			"margin_left": 0,
			"margin_right": 0,
			"page_number": "Hide",
		}
	).insert(ignore_permissions=True)
