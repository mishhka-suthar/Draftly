import frappe


@frappe.whitelist()
def render_letter_content(template, reference_doctype=None, reference_name=None):
    template_doc = frappe.get_doc("Template", template)

    context = {"doc": frappe._dict()}
    if reference_doctype and reference_name:
        context["doc"] = frappe.get_doc(reference_doctype, reference_name)

    return frappe.render_template(template_doc.draft_of_letter, context)
