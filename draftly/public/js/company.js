frappe.ui.form.on("Company", {
	draftly_extract_colours(frm) {
		if (frm.is_new()) {
			frappe.msgprint(__("Save the Company first."));
			return;
		}
		{
			frappe.call({
				method: "draftly.themes.extract_logo_colours",
				args: { company: frm.doc.name },
				freeze: true,
				freeze_message: __("Reading logo..."),
				callback(r) {
					const p = r.message;
					const sw = (c) =>
						`<span style="display:inline-block;width:18px;height:18px;border-radius:3px;background:${c};vertical-align:middle;border:1px solid #ccc"></span> ${c}`;
					frappe.confirm(
						`<p>${__("Suggested colours from your logo:")}</p>
						<p>${__("Primary")}: ${sw(p.primary)}<br>${__("Secondary")}: ${sw(p.secondary)}<br>${__(
							"Accent"
						)}: ${sw(p.accent)}</p>
						<p class="text-muted">${__(
							"Apply them to the form? You can still adjust them before saving."
						)}</p>`,
						() => {
							frm.set_value("draftly_primary_colour", p.primary);
							frm.set_value("draftly_secondary_colour", p.secondary);
							frm.set_value("draftly_accent_colour", p.accent);
						}
					);
				},
			});
		}
	},
});
