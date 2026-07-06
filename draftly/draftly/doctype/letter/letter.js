frappe.ui.form.on('Letter', {
    letter_template: function(frm) {
        if (!frm.doc.letter_template) return;

        frappe.call({
            method: 'draftly.draftly.api.render_letter_content',
            args: {
                template: frm.doc.letter_template,
                reference_doctype: frm.doc.reference_doctype,
                reference_name: frm.doc.reference_name
            },
            callback: function(r) {
                if (r.message) {
                    frm.set_value('content', r.message);
                }
            }
        });
    },

    reference_name: function(frm) {
        // Re-render if reference record changes after template is already picked
        if (frm.doc.letter_template && frm.doc.reference_name) {
            frm.trigger('letter_template');
        }
    }
});// Copyright (c) 2026, Mishhka Suthar and contributors
// For license information, please see license.txt

// frappe.ui.form.on("Letter", {
// 	refresh(frm) {

// 	},
// });
