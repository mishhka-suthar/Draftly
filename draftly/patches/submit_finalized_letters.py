import frappe


def execute():
	"""Finalized letters become submitted (locked). Content is not touched."""
	frappe.db.sql("update `tabLetter` set docstatus = 1 where status = 'Finalized' and docstatus = 0")
