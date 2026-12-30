const METHOD = "draftly.draftly.doctype.draftly_settings.draftly_settings.";

// fills the Model drop-down with the chosen provider's models
function load_models(frm) {
	const provider = frm.doc.ai_provider;
	const show = (models) => frm.set_df_property("ai_model", "options", ["", ...models]);
	// keep the saved model visible while the list loads
	show(frm.doc.ai_model ? [frm.doc.ai_model] : []);
	if (!provider) return Promise.resolve();
	return frappe.call({ method: METHOD + "list_models", args: { provider } }).then(({ message }) => {
		if (frm.doc.ai_provider !== provider) return; // changed while loading
		const current = frm.doc.ai_model;
		show(current && !message.models.includes(current) ? [current, ...message.models] : message.models);
		return message;
	});
}

function ask_key(frm) {
	const provider = frm.doc.ai_provider;
	if (!provider) {
		frappe.msgprint(__("Choose a provider first."));
		return;
	}
	const d = new frappe.ui.Dialog({
		title: __("API Key for {0}", [provider]),
		fields: [
			{ fieldname: "api_key", fieldtype: "Password", label: __("API Key"), reqd: 1,
				description: __("Replaces any saved key for this provider. It cannot be viewed afterwards.") },
		],
		primary_action_label: __("Save Key"),
		primary_action({ api_key }) {
			frappe.call({ method: METHOD + "set_api_key", args: { api_key, provider }, freeze: true }).then(() => {
				d.set_value("api_key", "");
				d.hide();
				frappe.show_alert({ message: __("API key saved. Now choose a model."), indicator: "green" });
				frm.reload_doc();
			});
		},
	});
	d.show();
	// no strength meter, and no browser autofill of a login password
	d.fields_dict.api_key.disable_password_checks?.();
	d.fields_dict.api_key.$input.attr("autocomplete", "new-password");
	// the key can be pasted in, but never revealed, copied or dragged out
	d.fields_dict.api_key.toggle_password?.remove();
	d.fields_dict.api_key.$input.on("copy cut dragstart", (e) => e.preventDefault());
}

frappe.ui.form.on("Draftly Settings", {
	refresh(frm) {
		frm.page.wrapper.addClass("draftly-no-attach");
		frm.add_custom_button(__("Set / Change API Key"), () => ask_key(frm));
		frm.add_custom_button(__("Test Connection"), () => {
			const { ai_provider: provider, ai_model: model } = frm.doc;
			if (!provider || !model) {
				frappe.msgprint(__("Choose a provider and a model first."));
				return;
			}
			frappe.call({
				method: METHOD + "test_connection",
				args: { provider, model },
				freeze: true,
				freeze_message: __("Testing connection..."),
			}).then(({ message }) =>
				frappe.msgprint({
					title: message.ok ? __("Connection works") : __("Connection failed"),
					indicator: message.ok ? "green" : "red",
					message: frappe.utils.escape_html(message.message),
				})
			);
		});
		frm.add_custom_button(__("Remove Key"), () => {
			const provider = frm.doc.ai_provider;
			if (!provider) return;
			frappe.confirm(__("Remove the saved API key for {0}?", [provider]), () =>
				frappe.call({ method: METHOD + "remove_api_key", args: { provider } }).then(() => frm.reload_doc())
			);
		});
		load_models(frm);
	},
	ai_provider(frm) {
		frm.set_value("ai_model", "");
		load_models(frm)?.then((message) => {
			if (message && !message.has_key) ask_key(frm);
		});
	},
});
