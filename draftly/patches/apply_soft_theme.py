import frappe

from draftly.dashboard_setup import HERO_STYLE
from draftly.patches.sync_icons import LOGO


def execute():
	"""Give existing sites the new logo and dashboard banner colours."""
	if frappe.db.exists("Custom HTML Block", "Draftly Hero"):
		frappe.db.set_value("Custom HTML Block", "Draftly Hero", "style", HERO_STYLE)
	if frappe.db.exists("Desktop Icon", "Draftly"):
		frappe.db.set_value("Desktop Icon", "Draftly", "logo_url", LOGO)
	frappe.clear_cache()
