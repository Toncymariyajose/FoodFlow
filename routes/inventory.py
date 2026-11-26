from decimal import Decimal, InvalidOperation

from flask import (
    Blueprint, render_template, request,
    redirect, url_for, flash, session, abort
)

from database import get_db

inventory = Blueprint("inventory", __name__)


def admin_only():
    if session.get("role") != "admin":
        abort(403)


@inventory.route("/stock")
def stock():
    if "user_id" not in session:
        return redirect(url_for("login"))

    if session.get("role") not in (
        "admin", "production", "accountant", "owner"
    ):
        abort(403)

    conn = get_db()
    cur = conn.cursor(dictionary=True)

    try:
        cur.execute("""
            SELECT i.item_name, i.item_type,
                   i.base_unit,
                   COALESCE(SUM(
                       l.quantity_in - l.quantity_out
                   ), 0) AS balance
            FROM inventory_items i
            LEFT JOIN stock_ledger l
              ON i.item_id = l.item_id
            GROUP BY i.item_id, i.item_name,
                     i.item_type, i.base_unit
            ORDER BY i.item_type, i.item_name
        """)

        items = cur.fetchall()
        return render_template("stock.html", items=items)

    finally:
        cur.close()
        conn.close()


@inventory.route("/purchase", methods=["GET", "POST"])
def purchase():
    admin_only()

    conn = get_db()
    cur = conn.cursor(dictionary=True)

    try:
        if request.method == "POST":
            try:
                supplier_id = int(request.form["supplier_id"])
                item_id = int(request.form["item_id"])
                qty = Decimal(request.form["quantity"])
                rate = Decimal(request.form["unit_cost"])

                if (
                    not qty.is_finite()
                    or not rate.is_finite()
                    or qty <= 0
                    or rate < 0
                    or qty.as_tuple().exponent < -3
                    or rate.as_tuple().exponent < -4
                ):
                    raise ValueError("Invalid quantity or rate")

                cur.execute("""
                    SELECT item_id FROM inventory_items
                    WHERE item_id = %s
                      AND item_type IN (
                          'raw_material', 'packaging'
                      )
                    FOR UPDATE
                """, (item_id,))

                if not cur.fetchone():
                    raise ValueError("Invalid purchase item")

                cur.execute("""
                    INSERT INTO purchases
                    (supplier_id, item_id, quantity,
                     unit_cost, purchased_by)
                    VALUES (%s, %s, %s, %s, %s)
                """, (
                    supplier_id, item_id, qty,
                    rate, session["user_id"]
                ))

                purchase_id = cur.lastrowid

                cur.execute("""
                    INSERT INTO stock_ledger
                    (item_id, transaction_type,
                     quantity_in, quantity_out,
                     unit_cost, source_type,
                     source_id, created_by)
                    VALUES (%s, 'PURCHASE', %s, 0,
                            %s, 'PURCHASE', %s, %s)
                """, (
                    item_id, qty, rate,
                    purchase_id, session["user_id"]
                ))

                conn.commit()
                flash("Purchase recorded.", "success")
                return redirect(url_for("inventory.stock"))

            except (
                ValueError, InvalidOperation, KeyError
            ):
                conn.rollback()
                flash("Check the purchase values.", "danger")

        cur.execute("""
            SELECT supplier_id, supplier_name
            FROM suppliers ORDER BY supplier_name
        """)
        suppliers = cur.fetchall()

        cur.execute("""
            SELECT item_id, item_name, base_unit
            FROM inventory_items
            WHERE item_type IN ('raw_material', 'packaging')
              AND is_active = TRUE
            ORDER BY item_name
        """)
        items = cur.fetchall()

        return render_template(
            "purchase.html",
            suppliers=suppliers,
            items=items
        )

    finally:
        cur.close()
        conn.close()