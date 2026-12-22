import frappe

ICONS = {"Draftly": "layout-dashboard", "Letter Category": "tags", "Letter": "file-text",
	"Template": "layers", "Letter Theme": "palette"}


def execute():
	"""Give the Draftly sidebar entries their own icons. Only the icon field of existing entries changes."""
	if not frappe.db.exists("Workspace Sidebar", "Draftly"):
		return
	for row in frappe.get_all("Workspace Sidebar Item", filters={"parent": "Draftly"}, fields=["name", "label", "icon"]):
		icon = ICONS.get(row.label)
		if icon and not row.icon:
			frappe.db.set_value("Workspace Sidebar Item", row.name, "icon", icon, update_modified=False)
	frappe.clear_cache()
