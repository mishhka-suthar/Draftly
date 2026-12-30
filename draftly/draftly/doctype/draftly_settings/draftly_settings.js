frappe.ui.form.on("Draftly Settings", {
	refresh(frm) {
		frm.disable_save();
		frm.page.wrapper.addClass("draftly-no-attach");
		const method = "draftly.draftly.doctype.draftly_settings.draftly_settings.";
		const done = (message) => () => {
			frappe.show_alert({ message, indicator: "green" });
			frm.reload_doc();
		};

		const choose_model = () =>
			frappe.call({ method: method + "list_models", freeze: true }).then(({ message: models }) => {
				const d = new frappe.ui.Dialog({
					title: __("Choose Model"),
					fields: [
						{ fieldname: "model", fieldtype: "Autocomplete", label: __("Model"), reqd: 1,
							options: models,
							description: __("{0} models available, newest first. Type to search.", [models.length]) },
					],
					primary_action_label: __("Use Model"),
					primary_action({ model }) {
						frappe.call({ method: method + "set_model", args: { model } }).then(() => {
							d.hide();
							done(__("Model saved"))();
						});
					},
				});
				d.show();
			});

		frm.add_custom_button(__("Choose Model"), choose_model);

		frm.add_custom_button(__("Set / Change API Key"), () => {
			const d = new frappe.ui.Dialog({
				title: __("Set API Key"),
				fields: [
					{ fieldname: "provider", fieldtype: "Select", label: __("Provider"), reqd: 1,
						options: ["OpenRouter", "OpenAI", "Anthropic", "Google Gemini", "DeepSeek", "Groq", "Mistral"],
						default: frm.doc.ai_provider || "OpenRouter" },
					{ fieldname: "api_key", fieldtype: "Password", label: __("New API Key"), reqd: 1,
						description: __("Replaces any saved key. It cannot be viewed afterwards.") },
				],
				primary_action_label: __("Save Key"),
				primary_action({ api_key, provider }) {
					frappe.call({ method: method + "set_api_key", args: { api_key, provider }, freeze: true }).then(() => {
						d.set_value("api_key", "");
						d.hide();
						done(__("API key saved"))();
						choose_model();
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
