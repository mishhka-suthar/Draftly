import frappe

# (label, doctype, icon) in display order; the "Draftly" workspace entry stays first
ENTRIES = [("Letter", "Letter", "file-text"), ("Template", "Template", "layers"),
	("Letter Category", "Letter Category", "tags"), ("Letter Theme", "Letter Theme", "palette")]


def execute():
	"""Add the Letter, Template and Letter Theme links to the Draftly sidebar. Idempotent."""
	if not frappe.db.exists("Sidebar", "Draftly"):
		return
	doc = frappe.get_doc("Sidebar", "Draftly")
	existing = {r.label: r for r in doc.items}
	if all(label in existing for label, _, _ in ENTRIES):
		return
	for label, dt, icon in ENTRIES:
		if label in existing:
			continue
		row = doc.append("items", {"label": label, "type": "Link", "link_type": "DocType", "link_to": dt,
			"icon": icon, "collapsible": 1, "open_in_new_tab": 1})
		existing[label] = row
	order = ["Draftly"] + [e[0] for e in ENTRIES]
	doc.items.sort(key=lambda r: order.index(r.label) if r.label in order else 99)
	for i, r in enumerate(doc.items, 1):
		r.idx = i
	doc.flags.ignore_permissions = True
	doc.save()
	frappe.clear_cache()
