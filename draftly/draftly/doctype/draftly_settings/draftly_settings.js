frappe.ui.form.on("Draftly Settings", {
	refresh(frm) {
		frm.disable_save();
		frm.page.wrapper.addClass("draftly-no-attach");
		const method = "draftly.draftly.doctype.draftly_settings.draftly_settings.";
		const done = (message) => () => {
			frappe.show_alert({ message, indicator: "green" });
			frm.reload_doc();
		};

		frm.add_custom_button(__("Set / Change API Key"), () => {
			const d = new frappe.ui.Dialog({
				title: __("Set API Key"),
				fields: [
					{ fieldname: "api_key", fieldtype: "Password", label: __("New API Key"), reqd: 1,
						description: __("Replaces any saved key. It cannot be viewed afterwards.") },
				],
				primary_action_label: __("Save Key"),
				primary_action({ api_key }) {
					frappe.call({ method: method + "set_api_key", args: { api_key }, freeze: true }).then(() => {
						d.set_value("api_key", "");
						d.hide();
						done(__("API key saved"))();
					});
				},
			});
			d.show();
			// no strength meter, and no browser autofill of a login password
			d.fields_dict.api_key.disable_password_checks?.();
			d.fields_dict.api_key.$input.attr("autocomplete", "new-password");
		});

		frm.add_custom_button(__("Remove Key"), () => {
			frappe.confirm(__("Remove the saved API key? AI drafting stops until a new one is set."), () =>
				frappe.call({ method: method + "remove_api_key" }).then(done(__("API key removed")))
			);
		});
	},
});
