import frappe


@frappe.whitelist()
def get_credit_status(customer, company):
    credit_limit = frappe.db.get_value("Customer", customer, "custom_credit_limit") or 0

    outstanding = frappe.db.sql("""
        SELECT SUM(outstanding_amount)
        FROM `tabSales Invoice`
        WHERE customer = %s
        AND company = %s
        AND docstatus = 1
    """, (customer, company))[0][0] or 0

    return {
        "credit_limit": credit_limit,
        "outstanding": outstanding
    }


def validate_credit_limit(doc, method):
    credit_limit = frappe.db.get_value("Customer", doc.customer, "custom_credit_limit") or 0

    if credit_limit <= 0:
        return

    outstanding = frappe.db.sql("""
        SELECT SUM(outstanding_amount)
        FROM `tabSales Invoice`
        WHERE customer = %s
        AND company = %s
        AND docstatus = 1
        AND name != %s
    """, (doc.customer, doc.company, doc.name or ""))[0][0] or 0

    if outstanding > credit_limit:
        frappe.throw(
            title="Credit Limit Exceeded",
            msg=(
                "Customer <b>{0}</b> has an Outstanding Amount of "
                "<b>{1:.2f}</b>, which exceeds the Credit Limit of "
                "<b>{2:.2f}</b>.<br><br>"
                "Please:<br>"
                "1. Increase the Credit Limit, OR<br>"
                "2. Reduce the Outstanding Amount."
            ).format(doc.customer, outstanding, credit_limit)
        )