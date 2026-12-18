// Letter fields that start from the Employee record but can be edited on the letter.
const EMPLOYEE_FIELD_MAP = {
    employee_name: 'employee_name',
    designation: 'designation',
    date_of_joining: 'date_of_joining',
    department: 'department',
    reports_to: 'reports_to',
    branch: 'branch',
    company: 'company',
    resignation_date: 'resignation_letter_date',
    reason_for_leaving: 'reason_for_leaving'
};

// Compare wording only: the editor rewrites markup on its own.
const plain_text = html => $('<div>').html(html || '').text().replace(/\s+/g, '');

function render_content(frm) {
    return frappe.call({
        method: 'draftly.draftly.api.render_letter_content_from_fields',
        args: { template: frm.doc.letter_template, doc: frm.doc }
    }).then(r => r.message || '');
}

async function set_content(frm, content) {
    await frm.set_value('content', content);
    frm.__rendered_text = plain_text(frm.doc.content);
    if (content.includes('[none]')) {
        frappe.show_alert({
            message: __('Some details are missing and show as [none]. Fill them in before finalizing.'),
            indicator: 'orange'
        }, 7);
    }
}

// Regenerate after the template or source record changes, asking first
// if that would replace text someone typed or saved earlier.
function auto_render(frm) {
    const template = frm.doc.letter_template;
    if (!template) return;

    render_content(frm).then(content => {
        if (frm.doc.letter_template !== template) return;
        const current = plain_text(frm.doc.content);
        if (!current || current === frm.__rendered_text) {
            set_content(frm, content);
        } else if (current !== plain_text(content)) {
            frappe.confirm(
                __('Replace the current content with a new draft from the template?'),
                () => set_content(frm, content)
            );
        }
    });
}

frappe.ui.form.on('Letter', {
    setup: function(frm) {
        frm.set_query('letter_template', () => ({ filters: { status: 'Active' } }));
    },

    refresh: function(frm) {
        if (frm.doc.docstatus === 1 && frm.doc.status === 'Finalized') {
            frm.add_custom_button(__('Send via WhatsApp'), () => {
                // open the tab synchronously (inside the click) so popup blockers allow it
                const tab = window.open('', '_blank');
                frappe.call({
                    method: 'draftly.draftly.api.get_whatsapp_link',
                    args: { name: frm.doc.name },
                    freeze: true,
                    callback(r) {
                        if (r.message && tab) {
                            tab.location = r.message;
                            frm.reload_doc();
                        } else {
                            if (tab) tab.close();
                            if (r.message) frappe.msgprint({ title: __('Popup blocked'), indicator: 'orange',
                                message: __('Allow popups for this site, then try again.') });
                        }
                    },
                    error() { if (tab) tab.close(); },
                });
            });
            if (frm.doc.whatsapp_status === 'Link Opened') {
                frm.add_custom_button(__('Mark as Sent'), () => {
                    frappe.call({ method: 'draftly.draftly.api.mark_whatsapp_sent', args: { name: frm.doc.name },
                        callback() { frm.reload_doc(); } });
                });
            }
            frm.add_custom_button(__('Send by Email'), () => {
                const d = new frappe.ui.Dialog({
                    title: __('Send Letter'),
                    fields: [{ fieldname: 'email', fieldtype: 'Data', options: 'Email', label: __('Send to'),
                        default: frm.doc.sent_to, reqd: 1,
                        description: __('Confirm the address before sending.') }],
                    primary_action_label: __('Send'),
                    primary_action(v) {
                        frappe.call({ method: 'draftly.draftly.doctype.letter.letter.send_letter',
                            args: { name: frm.doc.name, email: v.email }, freeze: true,
                            callback(r) { d.hide(); frappe.show_alert({ message: __('Sent to {0}', [r.message]), indicator: 'green' }); frm.reload_doc(); } });
                    },
                });
                d.show();
            });
        }

        frm.__rendered_text = null;
        frm.__previous_employee = frm.doc.employee;

        // Printing, PDF download and email are only allowed for Finalized letters
        // (also enforced on the server in letter.py).
        if (frm.doc.status !== 'Finalized' && frm.perm) {
            frm.perm.forEach(p => { p.print = 0; p.email = 0; });
            frm.toolbar.refresh();
        }
    },

    employee: function(frm) {
        const previous = frm.__previous_employee;
        const employee = frm.doc.employee;
        frm.__previous_employee = employee;

        // On the first selection fetch_from fills the empty fields. When switching
        // employees, replace the values so none carry over from the previous one.
        if (previous === employee) return;
        if (!previous) {
            auto_render(frm);
            return;
        }

        const load = employee
            ? frappe.db.get_value('Employee', employee, Object.values(EMPLOYEE_FIELD_MAP))
                  .then(r => r.message || {})
            : Promise.resolve({});

        load.then(values => {
            if (frm.doc.employee !== employee) return;
            const updates = Object.entries(EMPLOYEE_FIELD_MAP)
                .map(([field, source]) => frm.set_value(field, values[source] || null));
            Promise.all(updates).then(() => auto_render(frm));
        });
    },

    letter_template: function(frm) {
        auto_render(frm);
    },

    insert_field_values: function(frm) {
        if (!frm.doc.letter_template) {
            frappe.msgprint(__('Select a Letter Template first.'));
            return;
        }

        frappe.confirm(
            __('This will regenerate the Content editor using the current Recipient/Separation Details field values, replacing what is there now. Continue?'),
            () => render_content(frm).then(content => set_content(frm, content))
        );
    }
});
