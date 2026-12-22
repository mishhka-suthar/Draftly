import os

import frappe

PRINT_FORMAT = "Letter Print Format"


def after_install():
	create_print_format()
	create_brand_fields()
	from draftly.dashboard_setup import setup_dashboard

	setup_dashboard()


def create_brand_fields():
	"""Branding colours on Company and per-letter overrides. Idempotent."""
	from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

	colour = {"fieldtype": "Color", "no_copy": 0}
	create_custom_fields(
		{
			"Company": [
				{
					"fieldname": "draftly_brand_section",
					"fieldtype": "Section Break",
					"label": "Letter Branding (Draftly)",
					"insert_after": "company_description",
					"collapsible": 1,
				},
				dict(
					colour,
					fieldname="draftly_primary_colour",
					label="Primary Colour",
					insert_after="draftly_brand_section",
					description="Headings and key lines on letters.",
				),
				{
					"fieldname": "draftly_brand_col",
					"fieldtype": "Column Break",
					"insert_after": "draftly_primary_colour",
				},
				dict(
					colour,
					fieldname="draftly_secondary_colour",
					label="Secondary Colour",
					insert_after="draftly_brand_col",
				),
				dict(
					colour,
					fieldname="draftly_accent_colour",
					label="Accent Colour",
					insert_after="draftly_secondary_colour",
					description="Rules, ornaments and highlights.",
				),
				{
					"fieldname": "draftly_extract_colours",
					"fieldtype": "Button",
					"label": "Extract Colours from Logo",
					"insert_after": "draftly_accent_colour",
				},
			],
			"Letter": [
				{
					"fieldname": "design_section",
					"fieldtype": "Section Break",
					"label": "Design Colours (this letter only)",
					"insert_after": "sent_on",
					"collapsible": 1,
					"allow_on_submit": 1,
				},
				dict(
					colour,
					fieldname="override_primary_colour",
					label="Primary Colour",
					insert_after="design_section",
					allow_on_submit=1,
					no_copy=1,
					description="Leave empty to use the company colours.",
				),
				{
					"fieldname": "design_col",
					"fieldtype": "Column Break",
					"insert_after": "override_primary_colour",
				},
				dict(
					colour,
					fieldname="override_secondary_colour",
					label="Secondary Colour",
					insert_after="design_col",
					allow_on_submit=1,
					no_copy=1,
				),
				dict(
					colour,
					fieldname="override_accent_colour",
					label="Accent Colour",
					insert_after="override_secondary_colour",
					allow_on_submit=1,
					no_copy=1,
				),
				{
					"fieldname": "design_layout",
					"fieldtype": "Data",
					"label": "Print Design",
					"hidden": 1,
					"read_only": 1,
					"allow_on_submit": 1,
					"no_copy": 1,
					"insert_after": "override_accent_colour",
				},
				{
					"fieldname": "design_params",
					"fieldtype": "Long Text",
					"label": "Print Design Settings",
					"hidden": 1,
					"read_only": 1,
					"allow_on_submit": 1,
					"no_copy": 1,
					"insert_after": "design_layout",
				},
				{
					"fieldname": "design_theme",
					"fieldtype": "Link",
					"options": "Letter Theme",
					"label": "Print Theme",
					"hidden": 1,
					"read_only": 1,
					"allow_on_submit": 1,
					"no_copy": 1,
					"insert_after": "design_params",
				},
			],
		},
		update=True,
	)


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
