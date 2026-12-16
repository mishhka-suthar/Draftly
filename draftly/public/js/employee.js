frappe.ui.form.on('Employee', {
    refresh(frm) {
        if (frm.is_new() || !frappe.model.can_create('Letter')) return;
        frm.add_custom_button(__('Create Letter'), () => {
            frappe.new_doc('Letter', { employee: frm.doc.name });
        }, __('Create'));
    }
});
