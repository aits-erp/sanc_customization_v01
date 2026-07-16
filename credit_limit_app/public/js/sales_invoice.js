
frappe.ui.form.on('Sales Invoice', {
    customer: function(frm) {
        if (!frm.doc.customer) return;

        frappe.call({
            // method: "credit_limit_app.credit_limit_app.utils.get_credit_status",
            method: "credit_limit_app.utils.get_credit_status",
            args: {
                customer: frm.doc.customer,
                company: frm.doc.company
            },
            callback: function(r) {
                if (!r.message) return;

                var data = r.message;

                if (data.credit_limit > 0 && data.outstanding > data.credit_limit) {
                    frappe.msgprint({
                        title: __('Credit Limit Exceeded'),
                        indicator: 'red',
                        message: __('Customer') + ' <b>' + frm.doc.customer + '</b> ' +
                            __('has an Outstanding Amount of') + ' <b>' + data.outstanding.toFixed(2) + '</b>, ' +
                            __('which exceeds the Credit Limit of') + ' <b>' + data.credit_limit.toFixed(2) + '</b>.<br><br>' +
                            __('Please') + ':<br>' +
                            '1. ' + __('Increase the Credit Limit') + ', OR<br>' +
                            '2. ' + __('Reduce the Outstanding Amount') + '.'
                    });
                }
            }
        });
    }
});