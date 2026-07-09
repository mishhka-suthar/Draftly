import frappe

EMPTY_PLACEHOLDER = "[none]"


def _with_placeholders(value):
    if value is None:
        return EMPTY_PLACEHOLDER
    if isinstance(value, str) and not value.strip():
        return EMPTY_PLACEHOLDER
    if isinstance(value, list):
        return [_with_placeholders(row) for row in value]
    if isinstance(value, (dict, frappe._dict)):
        return _wrap_letter_doc(value)
    return value


def _wrap_letter_doc(doc):
    data = doc.as_dict() if hasattr(doc, "as_dict") else dict(doc)
    wrapped = frappe._dict()

    for key, value in data.items():
        if key.startswith("_"):
            continue
        wrapped[key] = _with_placeholders(value)

    return wrapped


@frappe.whitelist()
def render_letter_content(template, reference_doctype=None, reference_name=None):
    template_doc = frappe.get_doc("Template", template)

    context = {"doc": frappe._dict()}
    if reference_doctype and reference_name:
        context["doc"] = _wrap_letter_doc(frappe.get_doc(reference_doctype, reference_name))

    return frappe.render_template(template_doc.draft_of_letter, context)
