frappe.ui.form.on("Template", {
	refresh(frm) {
		frm.add_custom_button(__("Draft with AI"), () => {
			const d = new frappe.ui.Dialog({
				title: __("Draft with AI"),
				fields: [
					{
						fieldname: "prompt",
						fieldtype: "Small Text",
						label: __("Describe the letter"),
						reqd: 1,
						description: __(
							"Only this text is sent to the AI service. No employee data."
						),
					},
					{
						fieldname: "count",
						fieldtype: "Select",
						label: __("Number of drafts"),
						options: "1\n2\n3\n4\n5",
						default: "3",
					},
					{ fieldname: "results", fieldtype: "HTML" },
				],
				primary_action_label: __("Generate"),
				primary_action(v) {
					d.disable_primary_action();
					frappe.call({
						method: "draftly.ai.generate_drafts",
						args: { prompt: v.prompt, count: v.count },
						freeze: true,
						freeze_message: __("Drafting..."),
						callback(r) {
							const $r = d.get_field("results").$wrapper.empty();
							(r.message || []).forEach((x) => {
								const $c =
									$(`<div class="card p-3 mb-2"><b></b><div class="mt-2 small"></div>
									<button class="btn btn-xs btn-primary mt-2">${__("Use this draft")}</button></div>`);
								$c.find("b").text(x.title);
								$c.find(".small").html(x.html);
								$c.find("button").on("click", () => {
									frm.set_value("draft_of_letter", x.html);
									d.hide();
									frappe.show_alert({
										message: __("Draft added to the editor"),
										indicator: "green",
									});
								});
								$r.append($c);
							});
						},
						always() {
							d.enable_primary_action();
						},
					});
				},
			});
			d.show();
			d.$wrapper.addClass("draftly-dialog");
		});
	},
});
