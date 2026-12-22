import os
import re

import frappe


def _norm(text):
	return re.sub(r"\s+", "", text or "")


def execute():
	"""Switch an unmodified shipped print format to the layout dispatcher. A customised format is left alone."""
	if not frappe.db.exists("Print Format", "Letter Print Format"):
		return
	current = frappe.db.get_value("Print Format", "Letter Print Format", "html")
	if "draftly_theme" in (current or ""):
		return
	base = os.path.dirname(os.path.dirname(__file__))
	with open(os.path.join(base, "templates", "print", "classic.html")) as f:
		classic = f.read()
	if _norm(current) != _norm(classic):
		frappe.log_error(title="Draftly: print format was customised, layout dispatcher not applied")
		return
	with open(os.path.join(base, "reference", "letter_print_format.html")) as f:
		frappe.db.set_value("Print Format", "Letter Print Format", "html", f.read())
