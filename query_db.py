import frappe
import json

frappe.init(site='local.com', sites_path='/home/uvtech/frappe-bench/sites')
frappe.connect()
icons = frappe.db.get_values('Desktop Icon', {'label': 'Draftly'}, '*', as_dict=True)
for icon in icons:
    print(json.dumps(icon, default=str))
