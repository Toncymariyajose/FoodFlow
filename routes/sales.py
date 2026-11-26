from flask import (
    Blueprint, render_template, request,
    redirect, url_for, session, flash, abort
)
from database import get_db

sales = Blueprint("sales", __name__)


def require_role(*roles):
    if session.get("role") not in roles:
        abort(403)



@sales.route("/orders", methods=["GET", "POST"])
def orders():

    require_role("salesman", "admin", "accountant")

    conn = get_db()
    cur = conn.cursor(dictionary=True)

    try:
        if request.method == "POST":

            require_role("salesman")

            customer_id = int(request.form["customer_id"])
            product_id = int(request.form["product_id"])
            quantity = int(request.form["quantity"])

            if quantity <= 0:
                raise ValueError("Quantity must be positive")

            cur.execute("""
                SELECT selling_price FROM products
                WHERE product_id = %s
            """, (product_id,))
            product = cur.fetchone()

            cur.execute("""
                SELECT customer_id FROM customers
                WHERE customer_id = %s
            """, (customer_id,))

            if not product or not cur.fetchone():
                raise ValueError("Invalid customer or product")

            cur.execute("""
                INSERT INTO sales_orders
                (salesman_id, customer_id)
                VALUES (%s, %s)
            """, (session["user_id"], customer_id))

            order_id = cur.lastrowid

            cur.execute("""
                INSERT INTO sales_order_items
                (order_id, product_id, quantity, unit_price)
                VALUES (%s, %s, %s, %s)
            """, (
                order_id,
                product_id,
                quantity,
                product["selling_price"]
            ))

            conn.commit()

            flash("Order submitted successfully.", "success")

            return redirect(url_for("sales.orders"))

        cur.execute("""
            SELECT customer_id, customer_name
            FROM customers
        """)
        customers = cur.fetchall()

        cur.execute("""
            SELECT product_id, product_name, pack_size_g,
                   selling_price
            FROM products
        """)
        products = cur.fetchall()

        cur.execute("""
            SELECT
                o.order_id,
                c.customer_name,
                p.product_name,
                oi.quantity,
                oi.unit_price,
                o.status
            FROM sales_orders o
            JOIN customers c
                ON c.customer_id = o.customer_id
            JOIN sales_order_items oi
                ON oi.order_id = o.order_id
            JOIN products p
                ON p.product_id = oi.product_id
            WHERE (
                %s = 'admin'
                OR o.salesman_id = %s
                OR %s = 'accountant'
            )
            ORDER BY o.order_id DESC
        """, (
            session["role"].lower(),
            session["user_id"],
            session["role"].lower()
        ))

        orders = cur.fetchall()

        return render_template(
            "orders.html",
            customers=customers,
            products=products,
            orders=orders
        )

    except (ValueError, KeyError):
        conn.rollback()
        flash("Check your order values.", "danger")
        return redirect(url_for("sales.orders"))

    finally:
        cur.close()
        conn.close()

@sales.route("/orders/<int:order_id>/approve", methods=["POST"])
def approve(order_id):
    require_role("admin")
    conn = get_db()
    cur = conn.cursor(dictionary=True)

    try:
        cur.execute("""
            SELECT o.status, oi.product_id, oi.quantity
            FROM sales_orders o
            JOIN sales_order_items oi ON oi.order_id = o.order_id
            WHERE o.order_id = %s
            FOR UPDATE
        """, (order_id,))
        order = cur.fetchone()

        if not order or order["status"] != "submitted":
            raise ValueError("Order is not awaiting approval")

        cur.execute("""
            SELECT i.item_id,
                   COALESCE(SUM(l.quantity_in-l.quantity_out),0)
                   AS balance
            FROM inventory_items i
            LEFT JOIN stock_ledger l ON l.item_id = i.item_id
            WHERE i.product_id = %s
              AND i.item_type = 'finished_good'
            GROUP BY i.item_id
        """, (order["product_id"],))
        stock = cur.fetchone()

        if not stock or stock["balance"] < order["quantity"]:
            available = stock["balance"] if stock else 0
            raise ValueError(
                f"Insufficient stock. Available: {available} packets."
            )

        cur.execute("""
            UPDATE sales_orders SET status = 'approved'
            WHERE order_id = %s
        """, (order_id,))
        conn.commit()
        flash("Order approved.", "success")

    except ValueError as error:
        conn.rollback()
        flash(str(error), "danger")
    finally:
        cur.close()
        conn.close()

    return redirect(url_for("sales.orders"))