import frappe

from draftly.patches.set_sidebar_icons_v2 import ICONS

LOGO = "/assets/draftly/images/draftly-envelope.svg"


def execute():
	"""Set the sidebar icons and app logo, replacing whatever the site generated on its own."""
	for row in frappe.get_all("Sidebar Item", filters={"parent": "Draftly", "parenttype": "Sidebar"}, fields=["name", "label"]):
		if row.label in ICONS:
			frappe.db.set_value("Sidebar Item", row.name, "icon", ICONS[row.label])

	if frappe.db.exists("Desktop Icon", "Draftly"):
		frappe.db.set_value("Desktop Icon", "Draftly", "logo_url", LOGO)
	frappe.clear_cache()
