import frappe


def after_install():
	set_app_logo()


def set_app_logo():
	frappe.db.set_single_value("Website Settings", "app_logo", "/assets/draftly/images/draftly-logo.png")
