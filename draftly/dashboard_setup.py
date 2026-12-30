"""Draftly workspace dashboard: number cards, charts and the hero block.

Idempotent: safe to run on install and on every migrate-time patch. Everything here is a
standard Frappe record (Number Card, Dashboard Chart, Custom HTML Block), so the usual
permissions apply: people see counts and charts only for Letters they may already read."""

import json

import frappe

MODULE = "Draftly"
BRAND_BLUE, AMBER, INDIGO = "#181ED9", "#F5A524", "#181C9D"

CARDS = [
	# label, filters, dynamic filters, colour
	("Letters in Draft", [["Letter", "status", "=", "Draft"]], None, "#6D73FF"),
	("Awaiting My Approval", [["Letter", "status", "=", "Pending Approval"]],
		[["Letter", "owner", "!=", "frappe.session.user"]], AMBER),
	("Finalized Letters", [["Letter", "docstatus", "=", 1], ["Letter", "status", "=", "Finalized"]], None, "#0B8A4D"),
	("Issued This Month", [["Letter", "docstatus", "=", 1], ["Letter", "status", "=", "Finalized"],
		["Letter", "modified", "Timespan", "this month"]], None, BRAND_BLUE),
]

CHARTS = [
	dict(chart_name="Letters Issued per Month", chart_type="Count", document_type="Letter", based_on="modified",
		timeseries=1, time_interval="Monthly", timespan="Last Year", type="Bar", color=BRAND_BLUE,
		filters_json=json.dumps([["Letter", "docstatus", "=", 1], ["Letter", "status", "=", "Finalized"]])),
	dict(chart_name="Letters by Status", chart_type="Group By", document_type="Letter", group_by_type="Count",
		group_by_based_on="status", number_of_groups=6, type="Donut", color=INDIGO, filters_json="[]"),
]

HERO_HTML = """<div class="dl-hero">
  <div class="dl-hero-text">
    <p class="dl-eyebrow">DRAFTLY</p>
    <h2 class="dl-title"><span class="dl-greet">Welcome</span></h2>
    <p class="dl-sub">Draft, approve and send professional HR letters, all in one place.</p>
  </div>
  <div class="dl-actions">
    <button class="dl-btn dl-primary" data-act="letter">New Letter</button>
    <button class="dl-btn" data-act="template">New Template</button>
    <button class="dl-btn" data-act="list">All Letters</button>
  </div>
</div>"""

HERO_STYLE = """.dl-hero{position:relative;overflow:hidden;display:flex;flex-wrap:wrap;gap:18px;align-items:center;justify-content:space-between;
 padding:26px 30px;border-radius:16px;border-left:6px solid #f8a98f;color:#fff;font-family:Manrope,Inter,system-ui,sans-serif;
 background:linear-gradient(135deg,#563f9a 0%,#7259bb 100%);box-shadow:0 14px 32px rgba(114, 89, 187,.28)}
.dl-hero:before,.dl-hero:after{content:"";position:absolute;border-radius:50%;pointer-events:none}
.dl-hero:before{width:260px;height:260px;right:-60px;top:-110px;background:rgba(255, 255, 255,.08)}
.dl-hero:after{width:150px;height:150px;right:150px;bottom:-90px;background:rgba(249, 141, 108,.22)}
.dl-hero-text{position:relative;z-index:1;max-width:560px}
.dl-eyebrow{margin:0 0 6px;font-size:11px;font-weight:800;letter-spacing:.24em;color:#fbac93}
.dl-title{margin:0;font-weight:800;letter-spacing:-.025em;font-size:30px;line-height:1.2;color:#fff}
.dl-sub{margin:8px 0 0;font-size:14px;opacity:.88;line-height:1.5}
.dl-actions{position:relative;z-index:1;display:flex;flex-wrap:wrap;gap:10px}
.dl-btn{height:38px;padding:0 18px;border-radius:10px;border:1px solid rgba(255, 255, 255,.4);background:rgba(255, 255, 255,.12);color:#fff;
 font:700 13px Manrope,Inter,system-ui,sans-serif;cursor:pointer;transition:transform .18s ease,background .18s ease,box-shadow .18s ease}
.dl-btn:hover{background:rgba(255, 255, 255,.24);transform:translateY(-2px)}
.dl-btn:focus-visible{outline:2px solid #fbac93;outline-offset:2px}
.dl-primary{border:0;background:linear-gradient(135deg,#fbac93,#f98d6c 60%,#f98d6c);color:#4a2414;box-shadow:0 6px 16px rgba(249, 141, 108,.4)}
.dl-primary:hover{background:linear-gradient(135deg,#fbac93,#f98d6c 60%,#f98d6c);box-shadow:0 10px 22px rgba(249, 141, 108,.5)}
@media (prefers-reduced-motion:reduce){.dl-btn{transition:none}.dl-btn:hover{transform:none}}"""

HERO_SCRIPT = """const h = new Date().getHours();
const part = h < 12 ? "Good morning" : h < 18 ? "Good afternoon" : "Good evening";
const name = (frappe.boot.user && frappe.boot.user.first_name) || "";
root_element.querySelector(".dl-greet").textContent = name ? part + ", " + name : part;
const can = (dt) => frappe.model.can_create(dt);
root_element.querySelectorAll(".dl-btn").forEach((b) => {
  const act = b.dataset.act;
  if ((act === "letter" && !can("Letter")) || (act === "template" && !can("Template"))) { b.style.display = "none"; return; }
  b.addEventListener("click", () => {
    if (act === "letter") frappe.new_doc("Letter");
    else if (act === "template") frappe.new_doc("Template");
    else frappe.set_route("List", "Letter");
  });
});"""


def setup_dashboard():
	for label, filters, dynamic, colour in CARDS:
		if frappe.db.exists("Number Card", label):
			continue
		frappe.get_doc({
			"doctype": "Number Card", "label": label, "type": "Document Type", "document_type": "Letter",
			"function": "Count", "filters_json": json.dumps(filters), "color": colour, "is_public": 1,
			"is_standard": 0, "module": MODULE, "show_full_number": 1,
			"dynamic_filters_json": json.dumps(dynamic) if dynamic else None,
		}).insert(ignore_permissions=True)
	for chart in CHARTS:
		if frappe.db.exists("Dashboard Chart", chart["chart_name"]):
			continue
		frappe.get_doc({"doctype": "Dashboard Chart", "is_public": 1, "is_standard": 0, "module": MODULE,
			**chart}).insert(ignore_permissions=True)
		# Insert fills in the site currency, which would show a count of letters as money.
		frappe.db.set_value("Dashboard Chart", chart["chart_name"], "currency", None)
	name = "Draftly Hero"
	values = {"html": HERO_HTML, "style": HERO_STYLE, "script": HERO_SCRIPT, "private": 0}
	if frappe.db.exists("Custom HTML Block", name):
		frappe.db.set_value("Custom HTML Block", name, values)  # keep the block current
	else:
		frappe.get_doc({"doctype": "Custom HTML Block", "name": name, **values}).insert(ignore_permissions=True)
	# apply the workspace layout shipped in the app (cards above must exist first)
	frappe.reload_doc("draftly", "workspace", "draftly", force=True)
