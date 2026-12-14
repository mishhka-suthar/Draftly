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
    as_dict = getattr(doc, "as_dict", None)
    data = as_dict() if callable(as_dict) else dict(doc)
    wrapped = frappe._dict()

    for key, value in data.items():
        if key.startswith("_"):
            continue
        wrapped[key] = _with_placeholders(value)

    return wrapped


@frappe.whitelist()
def render_letter_content(template, reference_doctype=None, reference_name=None):
    template_doc = frappe.get_doc("Template", template)
    template_doc.check_permission("read")

    context = {"doc": frappe._dict()}
    if reference_doctype and reference_name:
        reference_doc = frappe.get_doc(reference_doctype, reference_name)
        reference_doc.check_permission("read")
        reference_doc.apply_fieldlevel_read_permissions()
        context["doc"] = _wrap_letter_doc(reference_doc)

    return frappe.render_template(template_doc.draft_of_letter, context)


@frappe.whitelist()
def render_letter_content_from_fields(template, doc):
    """Re-render the template using the Letter form's own current field values
    (e.g. Recipient/Separation Details fetched from the linked Employee),
    rather than a separate reference_doctype/reference_name lookup."""
    template_doc = frappe.get_doc("Template", template)
    template_doc.check_permission("read")
    doc = frappe.parse_json(doc) if isinstance(doc, str) else doc

    context = {"doc": _wrap_letter_doc(doc or {})}
    return frappe.render_template(template_doc.draft_of_letter, context)
