import frappe
import json

frappe.init(site='local.com', sites_path='/home/uvtech/frappe-bench/sites')
frappe.connect()

print("--- Existing Desktop Icons for Draftly ---")
existing = frappe.db.get_values("Desktop Icon", {"label": "Draftly"}, "*", as_dict=True)
for icon in existing:
    print(json.dumps(icon, default=str))

# Update Link-type icon
workspace_icon = frappe.db.get_value("Desktop Icon", {"label": "Draftly", "icon_type": "Link"})
if workspace_icon:
    doc = frappe.get_doc("Desktop Icon", workspace_icon)
    doc.logo_url = "/assets/draftly/images/draftly-logo.png"
    doc.icon_image = "/assets/draftly/images/draftly-logo.png"
    doc.save(ignore_permissions=True)
    print("Updated Link-type Desktop Icon for Draftly")

# Run create_desktop_icons to sync
from frappe.desk.doctype.desktop_icon.desktop_icon import create_desktop_icons
create_desktop_icons()
print("Ran create_desktop_icons()")

# Update App-type icon
app_icon = frappe.db.get_value("Desktop Icon", {"app": "draftly", "icon_type": "App"})
if app_icon:
    doc = frappe.get_doc("Desktop Icon", app_icon)
    doc.logo_url = "/assets/draftly/images/draftly-logo.png"
    doc.icon_image = "/assets/draftly/images/draftly-logo.png"
    doc.hidden = 0
    doc.save(ignore_permissions=True)
    print("Updated App-type Desktop Icon for Draftly (by app)")
else:
    app_icon_by_label = frappe.db.get_value("Desktop Icon", {"label": "Draftly", "icon_type": "App"})
    if app_icon_by_label:
        doc = frappe.get_doc("Desktop Icon", app_icon_by_label)
        doc.logo_url = "/assets/draftly/images/draftly-logo.png"
        doc.icon_image = "/assets/draftly/images/draftly-logo.png"
        doc.hidden = 0
        doc.save(ignore_permissions=True)
        print("Updated App-type Desktop Icon for Draftly (by label)")

frappe.db.commit()
print("Committed database changes")

print("--- Updated Desktop Icons for Draftly ---")
updated = frappe.db.get_values("Desktop Icon", {"label": "Draftly"}, "*", as_dict=True)
for icon in updated:
    print(json.dumps(icon, default=str))
