from flask import Blueprint, render_template, Response
from db import get_db_connection
import csv
import io

reports_bp = Blueprint('reports', __name__)


def fetch_report(query):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    try:
        cursor.execute(query)
        return cursor.fetchall()
    finally:
        cursor.close()
        conn.close()


def export_csv(data, filename, columns):
    output = io.StringIO()
    output.write('\ufeff')

    writer = csv.writer(output)
    writer.writerow(columns)

    for row in data:
        writer.writerow([row.get(col, '') for col in columns])

    return Response(
        output.getvalue(),
        mimetype='text/csv; charset=utf-8',
        headers={
            'Content-Disposition':
                f'attachment; filename={filename}'
        }
    )


STOCK_QUERY = """
SELECT
    i.item_name,
    i.base_unit,
    COALESCE(
        SUM(l.quantity_in - l.quantity_out), 0
    ) AS current_stock
FROM inventory_items i
LEFT JOIN stock_ledger l
    ON i.item_id = l.item_id
GROUP BY i.item_id, i.item_name, i.base_unit
ORDER BY i.item_name
"""


GST_QUERY = """
SELECT
    invoice_id,
    order_id,
    taxable_amount,
    cgst,
    sgst,
    igst,
    total_amount
FROM invoices
ORDER BY invoice_date
"""


PAYMENT_QUERY = """
SELECT
    i.invoice_id,
    i.order_id,
    i.total_amount,
    COALESCE(SUM(p.amount), 0) AS paid,
    i.total_amount - COALESCE(SUM(p.amount), 0)
        AS outstanding
FROM invoices i
LEFT JOIN payments p
    ON i.invoice_id = p.invoice_id
GROUP BY i.invoice_id, i.order_id, i.total_amount
ORDER BY i.invoice_id
"""


PRODUCTION_QUERY = """
SELECT
    pr.run_id,
    p.product_name,
    pr.expected_output,
    pr.actual_output,

    COALESCE((
        SELECT SUM(
            pri.actual_qty * COALESCE(
                (
                    SELECT pu.unit_cost
                    FROM purchases pu
                    WHERE pu.item_id = pri.item_id
                      AND pu.purchased_at <= pr.created_at
                    ORDER BY pu.purchased_at DESC,
                             pu.purchase_id DESC
                    LIMIT 1
                ), 0
            )
        )
        FROM production_run_items pri
        WHERE pri.run_id = pr.run_id
    ), 0) AS material_cost,

    COALESCE((
        SELECT SUM(amount)
        FROM production_expenses
        WHERE run_id = pr.run_id
          AND expense_type = 'labour'
    ), 0) AS labour_cost,

    COALESCE((
        SELECT SUM(amount)
        FROM production_expenses
        WHERE run_id = pr.run_id
          AND expense_type = 'gas'
    ), 0) AS gas_cost

FROM production_runs pr
JOIN products p
    ON pr.product_id = p.product_id
ORDER BY pr.created_at DESC
"""


@reports_bp.route('/reports')
def reports():

    stock_report = fetch_report(STOCK_QUERY)
    gst_report = fetch_report(GST_QUERY)
    payment_report = fetch_report(PAYMENT_QUERY)

    production_report = fetch_report(PRODUCTION_QUERY)

    for run in production_report:
        run['total_cost'] = (
            float(run['material_cost'] or 0)
            + float(run['labour_cost'] or 0)
            + float(run['gas_cost'] or 0)
        )

        output = float(run['actual_output'] or 0)

        run['cost_per_packet'] = (
            run['total_cost'] / output if output > 0 else 0
        )

    return render_template(
        'reports.html',
        stock_report=stock_report,
        gst_report=gst_report,
        payment_report=payment_report,
        production_report=production_report
    )


@reports_bp.route('/reports/export/stock')
def export_stock():
    return export_csv(
        fetch_report(STOCK_QUERY),
        'stock_report.csv',
        ['item_name', 'base_unit', 'current_stock']
    )


@reports_bp.route('/reports/export/gst')
def export_gst():
    return export_csv(
        fetch_report(GST_QUERY),
        'gst_report.csv',
        [
            'invoice_id', 'order_id', 'taxable_amount',
            'cgst', 'sgst', 'igst', 'total_amount'
        ]
    )


@reports_bp.route('/reports/export/payments')
def export_payments():
    return export_csv(
        fetch_report(PAYMENT_QUERY),
        'payment_report.csv',
        [
            'invoice_id', 'order_id', 'total_amount',
            'paid', 'outstanding'
        ]
    )


@reports_bp.route('/reports/export/production')
def export_production():

    data = fetch_report(PRODUCTION_QUERY)

    for run in data:
        run['total_cost'] = (
            float(run['material_cost'] or 0)
            + float(run['labour_cost'] or 0)
            + float(run['gas_cost'] or 0)
        )

        output = float(run['actual_output'] or 0)
        run['cost_per_packet'] = (
            run['total_cost'] / output if output > 0 else 0
        )

    return export_csv(
        data,
        'production_cost_report.csv',
        [
            'run_id', 'product_name', 'expected_output',
            'actual_output', 'material_cost', 'labour_cost',
            'gas_cost', 'total_cost', 'cost_per_packet'
        ]
    )
