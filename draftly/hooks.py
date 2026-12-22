app_name = "draftly"
app_title = "Draftly"
app_publisher = "Mishhka Suthar"
app_description = "Document Template Maker"
app_email = "mishka.suthar25@gmail.com"
app_license = "mit"

# Apps
# ------------------

required_apps = ["erpnext"]

app_logo_url = "/assets/draftly/images/draftly-logo.png"


add_to_apps_screen = [
	{
		"name": "draftly",
		"logo": "/assets/draftly/images/draftly-logo.png",
		"title": "Draftly",
		"route": "/app/draftly",
	}
]

# Includes in <head>
# ------------------

# include js, css files in header of desk.html
# app_include_css = "/assets/draftly/css/draftly.css"
app_include_js = "draftly.bundle.js"

# include js, css files in header of web template
# web_include_css = "/assets/draftly/css/draftly.css"
# web_include_js = "/assets/draftly/js/draftly.js"

# include custom scss in every website theme (without file extension ".scss")
# website_theme_scss = "draftly/public/scss/website"

# include js, css files in header of web form
# webform_include_js = {"doctype": "public/js/doctype.js"}
# webform_include_css = {"doctype": "public/css/doctype.css"}

# include js in page
# page_js = {"page" : "public/js/file.js"}

# include js in doctype views
doctype_js = {
	"Employee": "public/js/employee.js",
	"Company": "public/js/company.js",
	"Letter": "public/js/letter_design.js",
}
# doctype_list_js = {"doctype" : "public/js/doctype_list.js"}
# doctype_tree_js = {"doctype" : "public/js/doctype_tree.js"}
# doctype_calendar_js = {"doctype" : "public/js/doctype_calendar.js"}

# Svg Icons
# ------------------
# include app icons in desk
# app_include_icons = "draftly/public/icons.svg"

# Home Pages
# ----------

# application home page (will override Website Settings)
# home_page = "login"

# website user home page (by Role)
# role_home_page = {
# 	"Role": "home_page"
# }

# Generators
# ----------

# automatically create page for each record of this doctype
# website_generators = ["Web Page"]

# automatically load and sync documents of this doctype from downstream apps
# importable_doctypes = [doctype_1]

# Jinja
# ----------

# add methods and filters to jinja environment
# jinja = {
# 	"methods": "draftly.utils.jinja_methods",
# 	"filters": "draftly.utils.jinja_filters"
# }

# Installation
# ------------

# before_install = "draftly.install.before_install"
after_install = "draftly.install.after_install"

# Uninstallation
# ------------

# before_uninstall = "draftly.uninstall.before_uninstall"
# after_uninstall = "draftly.uninstall.after_uninstall"

# Integration Setup
# ------------------
# To set up dependencies/integrations with other apps
# Name of the app being installed is passed as an argument

# before_app_install = "draftly.utils.before_app_install"
# after_app_install = "draftly.utils.after_app_install"

# Integration Cleanup
# -------------------
# To clean up dependencies/integrations with other apps
# Name of the app being uninstalled is passed as an argument

# before_app_uninstall = "draftly.utils.before_app_uninstall"
# after_app_uninstall = "draftly.utils.after_app_uninstall"

# Build
# ------------------
# To hook into the build process

# after_build = "draftly.build.after_build"

# Desk Notifications
# ------------------
# See frappe.core.notifications.get_notification_config

# notification_config = "draftly.notifications.get_notification_config"

# Permissions
# -----------
# Permissions evaluated in scripted ways

# permission_query_conditions = {
# 	"Event": "frappe.desk.doctype.event.event.get_permission_query_conditions",
# }
#
# has_permission = {
# 	"Event": "frappe.desk.doctype.event.event.has_permission",
# }

# Document Events
# ---------------
# Hook on document methods and events

# doc_events = {
# 	"*": {
# 		"on_update": "method",
# 		"on_cancel": "method",
# 		"on_trash": "method"
# 	}
# }

# Scheduled Tasks
# ---------------

# scheduler_events = {
# 	"all": [
# 		"draftly.tasks.all"
# 	],
# 	"daily": [
# 		"draftly.tasks.daily"
# 	],
# 	"hourly": [
# 		"draftly.tasks.hourly"
# 	],
# 	"weekly": [
# 		"draftly.tasks.weekly"
# 	],
# 	"monthly": [
# 		"draftly.tasks.monthly"
# 	],
# }

# Testing
# -------

# before_tests = "draftly.install.before_tests"

# Extend DocType Class
# ------------------------------
#
# Specify custom mixins to extend the standard doctype controller.
# extend_doctype_class = {
# 	"Task": "draftly.custom.task.CustomTaskMixin"
# }

# Overriding Methods
# ------------------------------
#
# override_whitelisted_methods = {
# 	"frappe.desk.doctype.event.event.get_events": "draftly.event.get_events"
# }
#
# each overriding function accepts a `data` argument;
# generated from the base implementation of the doctype dashboard,
# along with any modifications made in other Frappe apps
# override_doctype_dashboards = {
# 	"Task": "draftly.task.get_dashboard_data"
# }

# exempt linked doctypes from being automatically cancelled
#
# auto_cancel_exempted_doctypes = ["Auto Repeat"]

# Ignore links to specified DocTypes when deleting documents
# -----------------------------------------------------------

# ignore_links_on_delete = ["Communication", "ToDo"]

# Request Events
# ----------------
# before_request = ["draftly.utils.before_request"]
# after_request = ["draftly.utils.after_request"]

# Job Events
# ----------
# before_job = ["draftly.utils.before_job"]
# after_job = ["draftly.utils.after_job"]

# User Data Protection
# --------------------

# user_data_fields = [
# 	{
# 		"doctype": "{doctype_1}",
# 		"filter_by": "{filter_by}",
# 		"redact_fields": ["{field_1}", "{field_2}"],
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_2}",
# 		"filter_by": "{filter_by}",
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_3}",
# 		"strict": False,
# 	},
# 	{
# 		"doctype": "{doctype_4}"
# 	}
# ]

# Authentication and authorization
# --------------------------------

# auth_hooks = [
# 	"draftly.auth.validate"
# ]

# Automatically update python controller files with type annotations for this app.
# export_python_type_annotations = True

# default_log_clearing_doctypes = {
# 	"Logging DocType Name": 30  # days to retain logs
# }

# Translation
# ------------
# List of apps whose translatable strings should be excluded from this app's translations.
# ignore_translatable_strings_from = []


has_permission = {
	"Letter": "draftly.draftly.doctype.letter.letter.has_permission",
}

fixtures = [
	{"dt": "Role", "filters": [["name", "in", ["Draftly User", "Draftly Approver", "Draftly Manager"]]]},
	{"dt": "Workflow", "filters": [["name", "=", "Letter Approval"]]},
	{
		"dt": "Workflow State",
		"filters": [["name", "in", ["Draft", "Pending Approval", "Finalized", "Rejected", "Cancelled"]]],
	},
	{
		"dt": "Workflow Action Master",
		"filters": [["name", "in", ["Submit for Approval", "Approve", "Reject", "Revise", "Cancel Letter"]]],
	},
]

doc_events = {
	"Company": {"validate": "draftly.themes.validate_brand_colours"},
	"Letter": {"validate": "draftly.themes.validate_brand_colours"},
}

jinja = {"methods": ["draftly.themes.draftly_theme", "draftly.themes.draftly_view"]}
