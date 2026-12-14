// Letter fields that start from the Employee record but can be edited on the letter.
const EMPLOYEE_FIELD_MAP = {
    designation: 'designation',
    date_of_joining: 'date_of_joining',
    department: 'department',
    reports_to: 'reports_to',
    branch: 'branch',
    company: 'company',
    resignation_date: 'resignation_letter_date',
    reason_for_leaving: 'reason_for_leaving'
};

frappe.ui.form.on('Letter', {
    setup: function(frm) {
        frm.set_query('letter_template', () => ({ filters: { status: 'Active' } }));
    },

    refresh: function(frm) {
        frm.__previous_employee = frm.doc.employee;
    },

    employee: function(frm) {
        const previous = frm.__previous_employee;
        const employee = frm.doc.employee;
        frm.__previous_employee = employee;

        // On the first selection fetch_from fills the empty fields. When switching
        // employees, replace the values so none carry over from the previous one.
        if (!previous || previous === employee) return;

        const load = employee
            ? frappe.db.get_value('Employee', employee, Object.values(EMPLOYEE_FIELD_MAP))
                  .then(r => r.message || {})
            : Promise.resolve({});

        load.then(values => {
            if (frm.doc.employee !== employee) return;
            Object.entries(EMPLOYEE_FIELD_MAP).forEach(([field, source]) => {
                frm.set_value(field, values[source] || null);
            });
        });
    },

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
    },

    insert_field_values: function(frm) {
        if (!frm.doc.letter_template) {
            frappe.msgprint(__('Select a Letter Template first.'));
            return;
        }

        frappe.confirm(
            __('This will regenerate the Content editor using the current Recipient/Separation Details field values, replacing what is there now. Continue?'),
            function() {
                frappe.call({
                    method: 'draftly.draftly.api.render_letter_content_from_fields',
                    args: {
                        template: frm.doc.letter_template,
                        doc: frm.doc
                    },
                    callback: function(r) {
                        if (r.message !== undefined) {
                            frm.set_value('content', r.message);
                            frappe.show_alert({
                                message: __('Content updated with current field values'),
                                indicator: 'green'
                            });
                        }
                    }
                });
            }
        );
    }
});// Copyright (c) 2026, Mishhka Suthar and contributors
// For license information, please see license.txt

// frappe.ui.form.on("Letter", {
// 	refresh(frm) {

// 	},
// });
