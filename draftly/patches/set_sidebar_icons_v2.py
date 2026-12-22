import frappe

ICONS = {"Draftly": "layout-dashboard", "Letter Category": "tags", "Letter": "file-text",
	"Template": "layers", "Letter Theme": "palette"}


def execute():
	"""Frappe v16 reads the module sidebar from `Sidebar` / `Sidebar Item`; the first patch wrote to the
	older Workspace Sidebar table. Fill in icons on the Draftly sidebar's entries that have none."""
	if not frappe.db.exists("Sidebar", "Draftly"):
		return
	for row in frappe.get_all("Sidebar Item", filters={"parent": "Draftly", "parenttype": "Sidebar"}, fields=["name", "label", "icon"]):
		icon = ICONS.get(row.label)
		if icon and not row.icon:
			frappe.db.set_value("Sidebar Item", row.name, "icon", icon, update_modified=False)
	frappe.clear_cache()
