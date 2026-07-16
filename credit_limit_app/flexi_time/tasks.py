import frappe
from frappe.utils import nowdate, add_days, getdate, time_diff_in_hours


def auto_checkout():
    today = nowdate()

    open_checkins = frappe.db.sql("""
        SELECT ec.employee, ec.time
        FROM `tabEmployee Checkin` ec
        WHERE ec.log_type = 'IN'
        AND DATE(ec.time) = %s
        AND NOT EXISTS (
            SELECT 1 FROM `tabEmployee Checkin` ec2
            WHERE ec2.employee = ec.employee
            AND ec2.log_type = 'OUT'
            AND DATE(ec2.time) = DATE(ec.time)
        )
    """, (today,), as_dict=True)

    for row in open_checkins:
        checkout_time = f"{today} 17:00:00"
        doc = frappe.new_doc("Employee Checkin")
        doc.employee = row.employee
        doc.log_type = "OUT"
        doc.time = checkout_time
        doc.insert(ignore_permissions=True)

    frappe.db.commit()


def get_last_week_monday_friday(reference_date=None):
    ref = getdate(reference_date or nowdate())
    days_since_monday = ref.weekday()
    this_monday = add_days(ref, -days_since_monday)
    last_monday = add_days(this_monday, -7)
    last_friday = add_days(last_monday, 4)
    return last_monday, last_friday


def get_daily_hours_from_checkins(employee, date):
    """
    Directly calculate hours worked on a given date from Employee Checkin
    IN/OUT pairs - does NOT depend on Attendance.working_hours at all.
    """
    checkins = frappe.get_all(
        "Employee Checkin",
        filters={
            "employee": employee,
            "time": ["between", [f"{date} 00:00:00", f"{date} 23:59:59"]]
        },
        fields=["log_type", "time"],
        order_by="time asc"
    )

    if not checkins:
        return 0

    first_in = None
    last_out = None

    for c in checkins:
        if c.log_type == "IN" and first_in is None:
            first_in = c.time
        if c.log_type == "OUT":
            last_out = c.time

    if first_in and last_out:
        hours = time_diff_in_hours(last_out, first_in)
        return round(hours, 2)

    return 0


def calculate_weekly_flexi_balance():
    week_start, week_end = get_last_week_monday_friday()

    employees = frappe.get_all("Employee", filters={"status": "Active"}, pluck="name")

    for employee in employees:
        total_hours = 0
        current_date = week_start
        while current_date <= week_end:
            total_hours += get_daily_hours_from_checkins(employee, current_date)
            current_date = add_days(current_date, 1)

        previous = frappe.get_all(
            "Working Hours Reconciliation",
            filters={"employee": employee},
            fields=["net_balance"],
            order_by="week_end_date desc",
            limit=1
        )
        previous_carry_forward = previous[0].net_balance if previous else 0

        standard_hours = 40
        net_balance = total_hours + previous_carry_forward - standard_hours

        if net_balance > 0:
            status = "Credit"
        elif net_balance == 0:
            status = "Balanced"
        elif previous_carry_forward < 0:
            status = "Salary Cut Applicable"
        else:
            status = "Deficit Pending"

        if frappe.db.exists("Working Hours Reconciliation", {"employee": employee, "week_start_date": week_start}):
            continue

        doc = frappe.new_doc("Working Hours Reconciliation")
        doc.employee = employee
        doc.week_start_date = week_start
        doc.week_end_date = week_end
        doc.total_hours_worked = total_hours
        doc.standard_hours = standard_hours
        doc.previous_carry_forward = previous_carry_forward
        doc.net_balance = net_balance
        doc.status = status
        doc.remarks = f"Worked {total_hours} hrs, carry forward {previous_carry_forward}, net {net_balance}"
        doc.insert(ignore_permissions=True)

    frappe.db.commit()
