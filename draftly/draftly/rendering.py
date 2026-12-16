"""Builds the data a Letter Template sees and renders it.

Templates read values as ``doc.<fieldname>``. Anything missing renders as
EMPTY_PLACEHOLDER, never as "None" or a blank, and a Letter that still contains
the placeholder cannot be marked Finalized.
"""

import datetime

import frappe
from frappe.utils import escape_html, formatdate, getdate

EMPTY_PLACEHOLDER = "[none]"
DATE_FORMAT = "dd MMMM yyyy"

# Candidate field -> Letter field it stands in for when there is no Employee record.
CANDIDATE_FIELD_MAP = {
	"candidate_name": "employee_name",
	"candidate_position": "designation",
	"candidate_start_date": "date_of_joining",
}

# Letter field -> Employee field used when the Letter field is empty.
EMPLOYEE_FIELD_MAP = {
	"employee_name": "employee_name",
	"designation": "designation",
	"date_of_joining": "date_of_joining",
	"department": "department",
	"reports_to": "reports_to",
	"branch": "branch",
	"company": "company",
	"relieving_date": "relieving_date",
	"resignation_date": "resignation_letter_date",
	"reason_for_leaving": "reason_for_leaving",
}


class LetterDate(datetime.date):
	"""A date that prints in full, and still works with formatdate() in templates."""

	def __str__(self):
		return formatdate(datetime.date(self.year, self.month, self.day), DATE_FORMAT)


class LetterContext(frappe._dict):
	"""Unknown fields read as the placeholder instead of None."""

	def __getattr__(self, key):
		if key.startswith("__"):
			raise AttributeError(key)
		return self.get(key, EMPTY_PLACEHOLDER)


def is_empty(value):
	return value is None or (isinstance(value, str) and not value.strip())


def to_template_value(value, fieldtype=None):
	if is_empty(value):
		return EMPTY_PLACEHOLDER
	if fieldtype == "Date" or (
		isinstance(value, datetime.date) and not isinstance(value, datetime.datetime)
	):
		date = getdate(value)
		return LetterDate(date.year, date.month, date.day)
	if isinstance(value, str):
		return escape_html(value)
	if isinstance(value, list):
		return [to_template_value(row) for row in value]
	if isinstance(value, dict):
		return LetterContext(
			{key: to_template_value(val) for key, val in value.items() if not key.startswith("_")}
		)
	return value


def _read_dict(doctype, name):
	doc = frappe.get_doc(doctype, name)
	doc.check_permission("read")
	doc.apply_fieldlevel_read_permissions()
	return doc.as_dict()


def build_context(letter):
	"""letter: the Letter's current field values, saved or not.

	Precedence: values on the Letter, then the linked Employee, then the
	reference document.
	"""
	letter = {key: value for key, value in letter.items() if not is_empty(value)}
	values = {}

	if letter.get("reference_doctype") and letter.get("reference_name"):
		values.update(_read_dict(letter["reference_doctype"], letter["reference_name"]))

	if letter.get("employee"):
		employee = _read_dict("Employee", letter["employee"])
		for field, source in EMPLOYEE_FIELD_MAP.items():
			if not is_empty(employee.get(source)):
				values[field] = employee[source]

	values.update(letter)

	if not letter.get("employee"):
		for source, target in CANDIDATE_FIELD_MAP.items():
			if not is_empty(letter.get(source)) and is_empty(letter.get(target)):
				values[target] = letter[source]

	if values.get("reports_to"):
		values["reports_to"] = (
			frappe.db.get_value("Employee", values["reports_to"], "employee_name") or values["reports_to"]
		)

	meta = frappe.get_meta("Letter")
	context = LetterContext()
	for field in meta.fields:
		context[field.fieldname] = EMPTY_PLACEHOLDER
	for key, value in values.items():
		if key.startswith("_"):
			continue
		field = meta.get_field(key)
		context[key] = to_template_value(value, field.fieldtype if field else None)

	return context


def render(template, letter):
	template_doc = frappe.get_doc("Template", template)
	template_doc.check_permission("read")
	return frappe.render_template(template_doc.draft_of_letter, {"doc": build_context(letter)})
