// Print design dialog: four options with previews that are the real PDF output.
frappe.provide("draftly");

draftly.image_url = function (frm, layout, params) {
	const q = new URLSearchParams({
		letter: frm.doc.name,
		layout: layout,
		params: JSON.stringify(params || {}),
	});
	return `/api/method/draftly.themes.preview_image?${q}`;
};

draftly.design_url = function (frm, layout, params) {
	const q = new URLSearchParams({
		letter: frm.doc.name,
		layout: layout,
		params: JSON.stringify(params || {}),
	});
	return `/api/method/draftly.themes.preview_pdf?${q}#toolbar=0&navpanes=0&view=FitH`;
};

// The saved design is applied by the print format itself, so this is exactly the PDF that email,
// WhatsApp and the archive use. Printing from the PDF viewer keeps footers and page numbers.
function open_pdf(frm, tab, download) {
	const url = `/api/method/frappe.utils.print_format.download_pdf?doctype=Letter&name=${encodeURIComponent(
		frm.doc.name
	)}&format=Letter%20Print%20Format&no_letterhead=1`;
	if (tab) {
		tab.location = url;
	} else {
		frappe.msgprint(__("Popup blocked. Allow popups for this site and try again."));
	}
}

// Custom design editor: a simple form on the left, the real PDF on the right.
draftly.open_editor = function (frm, data, start, on_done) {
	const brand = data.colours;
	const p = Object.assign(
		{
			layout: "minimal",
			density: "normal",
			font: "default",
			style: "default",
			rule: "medium",
			ornament: "line",
			closing_strip: "on",
			text_size: "normal",
			margins: "normal",
			logo: "show",
		},
		start || {}
	);
	const c = p.colours || brand;
	const sel = (name, label, list, def) => ({
		fieldname: name,
		fieldtype: "Select",
		label: __(label),
		default: def,
		options: list.map((x) => x[0]).join("\n"),
	});
	const fields = [
		sel("layout", "Base layout", [["minimal"], ["modern"], ["elegant"]], p.layout),
		{
			fieldname: "style",
			fieldtype: "Select",
			label: __("Style"),
			default: p.style,
			options: [
				{ value: "default", label: __("Layout default") },
				{ value: "accent", label: __("Accent colour leads") },
				{ value: "soft", label: __("Soft tints") },
				{ value: "solid", label: __("Solid colour blocks") },
				{ value: "outline", label: __("Outlined") },
			],
		},
		{ fieldname: "primary", fieldtype: "Color", label: __("Primary"), default: c.primary },
		{
			fieldname: "secondary",
			fieldtype: "Color",
			label: __("Secondary"),
			default: c.secondary,
		},
		{ fieldname: "accent", fieldtype: "Color", label: __("Accent"), default: c.accent },
		{
			fieldname: "font",
			fieldtype: "Select",
			label: __("Font"),
			default: p.font,
			options: [
				{ value: "default", label: __("Layout default") },
				{ value: "inter", label: __("Inter (clean sans)") },
				{ value: "manrope", label: __("Manrope (modern sans)") },
				{ value: "lora", label: __("Lora (classic serif)") },
				{ value: "cormorant", label: __("Cormorant Garamond (refined serif)") },
				{ value: "playfair", label: __("Playfair + Lora (elegant)") },
				{ value: "editorial", label: __("Playfair + Inter (editorial)") },
			],
		},
		sel("text_size", "Text size", [["small"], ["normal"], ["large"]], p.text_size),
		sel("density", "Spacing", [["compact"], ["normal"], ["airy"]], p.density),
		sel("margins", "Side margins", [["narrow"], ["normal"], ["wide"]], p.margins),
		{
			fieldname: "logo",
			fieldtype: "Check",
			label: __("Show logo"),
			default: p.logo !== "hide" ? 1 : 0,
		},
		{
			fieldname: "closing_strip",
			fieldtype: "Check",
			label: __("Contact details in footer"),
			default: p.closing_strip !== "off" ? 1 : 0,
		},
		sel("rule", "Line weight", [["thin"], ["medium"], ["bold"]], p.rule),
		sel(
			"ornament",
			"Decorative element",
			[["none"], ["line"], ["square"], ["diamond"]],
			p.ornament
		),
		{ fieldtype: "Column Break" },
		{ fieldtype: "HTML", fieldname: "preview" },
	];
	// every input field refreshes the preview itself; Colour pickers do not fire plain DOM events
	fields.forEach((f) => {
		if (f.fieldname && f.fieldtype !== "HTML") f.change = () => refresh();
	});
	const d = new frappe.ui.Dialog({
		title: __("Customise design"),
		size: "extra-large",
		fields,
		primary_action_label: __("Use this design"),
		primary_action: () => {
			const v = collect();
			d.hide();
			on_done(v.layout, v.params, "");
		},
	});
	const can_save =
		frappe.user.has_role("Draftly Manager") || frappe.user.has_role("System Manager");
	if (can_save) {
		d.add_custom_action(__("Save as reusable theme"), () => {
			const v = collect();
			frappe.prompt(
				[
					{
						fieldname: "theme_name",
						fieldtype: "Data",
						label: __("Theme name"),
						reqd: 1,
					},
					{
						fieldname: "make_default",
						fieldtype: "Check",
						label: __("Use as the company default for new letters"),
					},
				],
				(x) =>
					frappe.call({
						method: "draftly.themes.save_custom_theme",
						args: {
							company: data.company,
							theme_name: x.theme_name,
							layout: v.layout,
							params: JSON.stringify(v.params),
							make_default: x.make_default ? 1 : 0,
						},
						callback(r) {
							d.hide();
							on_done(v.layout, v.params, r.message.name, r.message);
						},
					}),
				__("Save theme")
			);
		});
	}
	const same = (a, b) => (a || "").toLowerCase() === (b || "").toLowerCase();
	function collect() {
		const v = d.get_values(true) || {};
		const params = {
			density: v.density,
			font: v.font,
			style: v.style,
			rule: v.rule,
			ornament: v.ornament,
			text_size: v.text_size,
			margins: v.margins,
			logo: v.logo ? "show" : "hide",
			closing_strip: v.closing_strip ? "on" : "off",
		};
		const colours = { primary: v.primary, secondary: v.secondary, accent: v.accent };
		if (
			colours.primary &&
			colours.secondary &&
			colours.accent &&
			!(
				same(colours.primary, brand.primary) &&
				same(colours.secondary, brand.secondary) &&
				same(colours.accent, brand.accent)
			)
		) {
			params.colours = colours;
		}
		return { layout: v.layout, params };
	}
	let timer = null;
	function refresh() {
		clearTimeout(timer);
		timer = setTimeout(() => {
			const v = collect();
			d.fields_dict.preview.$wrapper.html(
				`<iframe src="${draftly.design_url(
					frm,
					v.layout,
					v.params
				)}" style="width:100%;height:620px;border:1px solid var(--border-color);border-radius:6px;background:#f4f5f6"></iframe>
				 <div class="text-muted small" style="margin-top:4px">${__(
						"This is the real PDF. It updates a moment after each change."
					)}</div>`
			);
		}, 800);
	}
	d.show();
	d.$wrapper.addClass("draftly-dialog");
	d.$wrapper.find(".modal-dialog").css("max-width", "1250px");
	refresh();
};

// Sharing helpers used by the design dialog. Both use the design already saved on the letter.
draftly.share_whatsapp = function (frm, tab) {
	frappe.call({
		method: "draftly.draftly.api.get_whatsapp_link",
		args: { name: frm.doc.name },
		freeze: true,
		callback(r) {
			if (r.message && tab) {
				tab.location = r.message;
				frm.reload_doc();
			} else {
				if (tab) tab.close();
				if (r.message)
					frappe.msgprint({
						title: __("Popup blocked"),
						indicator: "orange",
						message: __("Allow popups for this site, then try again."),
					});
			}
		},
		error() {
			if (tab) tab.close();
		},
	});
};

draftly.share_email = function (frm) {
	const d = new frappe.ui.Dialog({
		title: __("Send Letter"),
		fields: [
			{
				fieldname: "email",
				fieldtype: "Data",
				options: "Email",
				label: __("Send to"),
				default: frm.doc.sent_to,
				reqd: 1,
				description: __("Confirm the address before sending."),
			},
		],
		primary_action_label: __("Send"),
		primary_action(v) {
			frappe.call({
				method: "draftly.draftly.doctype.letter.letter.send_letter",
				args: { name: frm.doc.name, email: v.email },
				freeze: true,
				callback(r) {
					d.hide();
					frappe.show_alert({
						message: __("Sent to {0}", [r.message]),
						indicator: "green",
					});
					frm.reload_doc();
				},
			});
		},
	});
	d.show();
	d.$wrapper.addClass("draftly-dialog");
};

draftly.open_design_dialog = function (frm) {
	frappe.call({
		method: "draftly.themes.get_design_dialog_data",
		args: { letter: frm.doc.name },
		callback(r) {
			const data = r.message;
			const state = { choice: null, options: [], data };
			const d = new frappe.ui.Dialog({
				title: __("Choose a design"),
				size: "extra-large",
				fields: [{ fieldtype: "HTML", fieldname: "body" }],
				primary_action_label: __("Open PDF to print"),
				primary_action: () => finish(false),
				secondary_action_label: __("Download PDF"),
				secondary_action: () => finish(true),
			});
			if (frm.doc.docstatus === 1 && frm.doc.status === "Finalized") {
				// Send with the design chosen here: save it on the letter first, then share.
				const with_design = (go, tab) => {
					if (!state.choice || !state.choice.layout) {
						if (tab) tab.close();
						frappe.msgprint(__("Select a design first."));
						return;
					}
					frappe.call({
						method: "draftly.themes.set_letter_design",
						args: {
							letter: frm.doc.name,
							layout: state.choice.layout,
							params: JSON.stringify(state.choice.params || {}),
							theme: state.choice.theme || "",
						},
						callback() {
							go();
						},
						error() {
							if (tab) tab.close();
						},
					});
				};
				d.add_custom_action(__("Send via WhatsApp"), () => {
					const tab = window.open("", "_blank"); // inside the click, so popup blockers allow it
					with_design(() => {
						d.hide();
						draftly.share_whatsapp(frm, tab);
					}, tab);
				});
				d.add_custom_action(__("Send by Email"), () => {
					with_design(() => {
						d.hide();
						draftly.share_email(frm);
					});
				});
				// space the two send buttons apart
				d.$wrapper
					.find(".custom-actions")
					.css({ display: "flex", gap: "12px", alignItems: "center" });
				d.$wrapper.find(".custom-actions .btn").css("margin", 0);
			}
			const $b = d.fields_dict.body.$wrapper;
			$b.html(`
				<div class="dl-brand"></div>
				<div class="dl-status text-muted small" style="margin-bottom:8px"></div>
				<div class="dl-grid" style="display:grid;grid-template-columns:repeat(5,1fr);gap:12px"></div>
				<div style="margin-top:10px" class="small text-muted">
					<a class="dl-refresh">${__("Suggest new designs")}</a>
				</div>`);
			d.show();
			d.$wrapper.addClass("draftly-dialog");

			function card(o, i, extra) {
				const sel = state.choice && state.choice.key === o.key;
				return `<div class="dl-card${sel ? " dl-selected" : ""}" data-i="${i}" role="button" tabindex="0" aria-pressed="${sel ? "true" : "false"}" style="border:2px solid ${
					sel ? "var(--primary)" : "var(--border-color)"
				};border-radius:8px;padding:6px;cursor:pointer">
					<div style="font-weight:600;margin-bottom:4px">${frappe.utils.escape_html(o.label)}</div>
					<div class="dl-frame" style="min-height:120px;overflow:hidden;position:relative;background:#f4f5f6">
						${
							o.src
								? `<img data-src="${draftly.image_url(
										frm,
										o.layout,
										o.params
								  )}" data-pdf="${o.src}" style="width:100%;display:block" alt="">`
								: `<div class="text-muted small" style="padding:14px">${
										o.note || ""
								  }</div>`
						}
					</div>${extra || ""}</div>`;
			}

			function render() {
				const $g = $b.find(".dl-grid").empty();
				state.options.forEach((o, i) => {
					let extra = "";
					if (o.key === "custom") {
						if (state.data.custom_themes.length) {
							extra =
								`<select class="form-control input-xs dl-custom" style="margin-top:6px">` +
								state.data.custom_themes
									.map(
										(t, k) =>
											`<option value="${k}" ${
												state.customIdx === k ? "selected" : ""
											}>${frappe.utils.escape_html(t.theme_name)}</option>`
									)
									.join("") +
								`</select>`;
						}
						extra += `<button class="btn btn-xs btn-default dl-edit" style="margin-top:6px;width:100%">${
							o.layout ? __("Customise...") : __("Create a custom design")
						}</button>`;
					}
					$g.append(card(o, i, extra));
				});
				// Thumbnails are images of the real PDF's first page; if the server cannot make them, use the PDF frame.
				$g.find("img[data-src]").each(function () {
					const img = this,
						$f = $(img).closest(".dl-frame");
					img.onload = () => $f.css("height", "auto");
					img.onerror = () => {
						const k = $f.width() / 800;
						$f.css("height", Math.round(1131 * k) + "px");
						$f.html(
							`<iframe src="${img.dataset.pdf}" style="width:800px;height:1131px;border:0;pointer-events:none;transform-origin:0 0;transform:scale(${k});position:absolute;left:0;top:0"></iframe>`
						);
					};
					img.src = img.dataset.src;
				});
				$g.find(".dl-edit").on("click", function () {
					const o = state.options.find((x) => x.key === "custom");
					const start = o.layout ? Object.assign({ layout: o.layout }, o.params) : null;
					draftly.open_editor(frm, state.data, start, (layout, params, theme, saved) => {
						if (saved) {
							state.data.custom_themes.push(saved);
							state.customIdx = state.data.custom_themes.length - 1;
						}
						o.layout = layout;
						o.params = params;
						o.theme = theme;
						o.src = draftly.design_url(frm, layout, params);
						state.choice = o;
						render();
					});
				});
				$g.find(".dl-card").on("keydown", function (e) {
					if (e.key === "Enter" || e.key === " ") {
						if ($(e.target).is("select, button, input, a")) return;
						e.preventDefault();
						$(this).trigger("click");
					}
				});
				$g.find(".dl-card").on("click", function (e) {
					if ($(e.target).is("select, button")) return;
					state.choice = state.options[$(this).data("i")];
					render();
				});
				$g.find(".dl-custom").on("change", function () {
					state.customIdx = parseInt(this.value);
					buildCustom();
					state.choice = state.options.find((x) => x.key === "custom");
					render();
				});
			}

			function buildCustom() {
				const t = state.data.custom_themes[state.customIdx || 0];
				const o = state.options.find((x) => x.key === "custom");
				if (!t) {
					o.note = __("No custom design yet. Use the button below to create one.");
					o.src = null;
				} else {
					o.layout = t.layout;
					o.params = t.params;
					o.theme = t.name;
					o.src = draftly.design_url(frm, t.layout, t.params);
				}
			}

			function load(refresh) {
				$b.find(".dl-status").text(__("Preparing designs..."));
				frappe.call({
					method: "draftly.theme_ai.design_options",
					args: {
						company: state.data.company,
						letter_type: state.data.category,
						refresh: refresh ? 1 : 0,
						previous: refresh
							? Object.fromEntries((state.options || []).map((o) => [o.key, o.params]))
							: null,
					},
					callback(r) {
						const res = r.message;
						state.options = [
							{
								key: "classic",
								label: __("Classic (current)"),
								layout: "classic",
								params: {},
								src: draftly.design_url(frm, "classic", {}),
							},
						].concat(
							res.options.map((o) => ({
								...o,
								src: draftly.design_url(frm, o.layout, o.params),
							}))
						);
						state.options.push({
							key: "custom",
							label: __("Custom"),
							layout: null,
							params: {},
						});
						state.customIdx = 0;
						buildCustom();
						state.choice = null;
						$b.find(".dl-status").text(
							res.source === "preset"
								? __(
										"Showing built-in designs (AI suggestions unavailable right now)."
								  )
								: __("Designs are suggested for your brand colours.")
						);
						render();
					},
				});
			}

			function brandStep() {
				if (state.data.has_branding) return;
				const c = state.data.colours;
				$b.find(".dl-brand").html(`
					<div class="alert alert-warning" style="margin-bottom:10px">
						<div style="margin-bottom:6px"><b>${__("No brand colours are set.")}</b> ${__(
					"Pick colours for this letter, or continue with the defaults."
				)}</div>
						<input type="color" class="dl-c1" value="${c.primary}"> <input type="color" class="dl-c2" value="${
					c.secondary
				}"> <input type="color" class="dl-c3" value="${c.accent}">
						<button class="btn btn-xs btn-default dl-suggest">${__("Suggest with AI")}</button>
						<button class="btn btn-xs btn-primary dl-apply">${__("Use for this letter")}</button>
					</div>`);
				$b.find(".dl-suggest").on("click", () => {
					frappe.prompt(
						{
							fieldname: "style",
							fieldtype: "Data",
							label: __("Style (for example calm, bold)"),
							default: "professional",
						},
						(v) =>
							frappe.call({
								method: "draftly.theme_ai.suggest_palette",
								args: { style: v.style },
								callback(r) {
									$b.find(".dl-c1").val(r.message.primary);
									$b.find(".dl-c2").val(r.message.secondary);
									$b.find(".dl-c3").val(r.message.accent);
								},
							}),
						__("Suggest colours")
					);
				});
				$b.find(".dl-apply").on("click", () =>
					frappe.call({
						method: "draftly.themes.set_letter_colours",
						args: {
							letter: frm.doc.name,
							primary: $b.find(".dl-c1").val(),
							secondary: $b.find(".dl-c2").val(),
							accent: $b.find(".dl-c3").val(),
						},
						callback() {
							state.data.has_branding = true;
							$b.find(".dl-brand").empty();
							load(false);
						},
					})
				);
			}

			function finish(download) {
				if (!state.choice || !state.choice.layout) {
					frappe.msgprint(__("Select a design first."));
					return;
				}
				// Open the tab now (inside the click) so the popup blocker allows it; fill it in afterwards.
				const tab = window.open("", "_blank");
				frappe.call({
					method: "draftly.themes.set_letter_design",
					args: {
						letter: frm.doc.name,
						layout: state.choice.layout,
						params: JSON.stringify(state.choice.params || {}),
						theme: state.choice.theme || "",
					},
					callback() {
						d.hide();
						open_pdf(frm, tab, download);
					},
					error() {
						if (tab) tab.close();
					},
				});
			}

			$b.find(".dl-refresh").on("click", () => load(true));
			brandStep();
			load(false);
		},
	});
};
