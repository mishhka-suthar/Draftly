import frappe


def execute():
	"""The Draftly charts count letters; a stored currency made them read as money."""
	for name in ("Letters by Status", "Letters Issued per Month"):
		if frappe.db.exists("Dashboard Chart", name):
			frappe.db.set_value("Dashboard Chart", name, "currency", None)
	frappe.clear_cache()
