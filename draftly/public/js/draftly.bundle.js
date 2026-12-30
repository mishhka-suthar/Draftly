// Draftly desk bundle: switches the Draftly design system on for Draftly screens only, and dresses
// the Letter form's "Print & Send" button. The styles live in scss/draftly.bundle.scss.
(function () {
	const DOCTYPES = ["Letter", "Letter Category", "Letter Theme", "Template", "Draftly Settings"];
	function sync() {
		const r = (frappe.get_route && frappe.get_route()) || [];
		const on = (r[0] === "Workspaces" && /^draftly$/i.test(r[1] || "")) ||
			((r[0] === "Form" || r[0] === "List" || r[0] === "Report") && DOCTYPES.includes(r[1]));
		document.body.classList.toggle("draftly-ui", !!on);
	}
	$(document).on("page-change", () => { sync(); setTimeout(sync, 300); });
	if (frappe.router && frappe.router.on) frappe.router.on("change", () => setTimeout(sync, 0));
	$(() => { sync(); setTimeout(sync, 800); });

	const ICON = '<span class="ds-icon" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M22 2 11 13"/><path d="M22 2 15 22l-4-9-9-4 20-7z"/></svg></span>';
	function decorate(frm) {
		const label = __("Print & Send");
		const $b = frm.custom_buttons && frm.custom_buttons[label];
		if (!$b || !$b.length || $b.hasClass("draftly-print-send")) return;
		$b.addClass("draftly-print-send").attr("aria-label", __("Print and send this letter"))
			.html(ICON + '<span class="ds-label">' + frappe.utils.escape_html(label) + "</span>");
	}
	frappe.ui.form.on("Letter", { refresh(frm) { sync(); setTimeout(() => decorate(frm), 0); } });
})();
