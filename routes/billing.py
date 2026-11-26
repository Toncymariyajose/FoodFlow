
from flask import (
    Blueprint, session, redirect,
    url_for, flash, abort, request
)
from database import get_db
from decimal import Decimal, ROUND_HALF_UP, InvalidOperation

billing = Blueprint("billing", __name__)


# ==========================================
# GENERATE GST INVOICE
# ==========================================

@billing.route("/invoice/<int:order_id>", methods=["POST"])
def create_invoice(order_id):

    if session.get("role", "").lower() != "admin":
        abort(403)

    conn = get_db()
    cursor = conn.cursor(dictionary=True)

    try:
        conn.start_transaction()

        cursor.execute("""
            SELECT *
            FROM sales_orders
            WHERE order_id = %s
            FOR UPDATE
        """, (order_id,))

        order = cursor.fetchone()

        if not order or order["status"] != "approved":
            raise ValueError("Order must be approved first.")

        cursor.execute("""
            SELECT invoice_id
            FROM invoices
            WHERE order_id = %s
        """, (order_id,))

        if cursor.fetchone():
            raise ValueError("Invoice already exists.")

        cursor.execute("""
            SELECT SUM(quantity * unit_price) AS amount
            FROM sales_order_items
            WHERE order_id = %s
        """, (order_id,))

        result = cursor.fetchone()

        if not result or result["amount"] is None:
            raise ValueError("No order items found.")

        taxable = Decimal(str(result["amount"]))

        if taxable <= 0:
            raise ValueError("Invalid invoice amount.")

        cgst = (taxable * Decimal("0.025")).quantize(
            Decimal("0.01"),
            rounding=ROUND_HALF_UP
        )

        sgst = cgst
        igst = Decimal("0.00")

        total = taxable + cgst + sgst

        cursor.execute("""
            INSERT INTO invoices
            (order_id, taxable_amount, cgst, sgst,
             igst, total_amount)
            VALUES (%s, %s, %s, %s, %s, %s)
        """, (
            order_id,
            taxable,
            cgst,
            sgst,
            igst,
            total
        ))

        cursor.execute("""
            UPDATE sales_orders
            SET status = 'invoiced'
            WHERE order_id = %s
        """, (order_id,))

        conn.commit()

        flash("GST invoice generated successfully!", "success")

    except ValueError as e:
        conn.rollback()
        flash(str(e), "danger")

    except Exception:
        conn.rollback()
        raise

    finally:
        cursor.close()
        conn.close()

    return redirect(url_for("sales.orders"))


# ==========================================
# DISPATCH ORDER
# ==========================================


@billing.route("/dispatch/<int:order_id>", methods=["POST"])
def dispatch_order(order_id):

    if session.get("role", "").lower() != "admin":
        abort(403)

    conn = get_db()

    # IMPORTANT: buffered=True fixes unread result errors
    cursor = conn.cursor(dictionary=True, buffered=True)

    try:
        conn.start_transaction()

        cursor.execute("""
            SELECT status
            FROM sales_orders
            WHERE order_id = %s
            FOR UPDATE
        """, (order_id,))

        order = cursor.fetchone()

        if not order or order["status"] != "invoiced":
            raise ValueError(
                "Order must be invoiced and not already dispatched."
            )

        cursor.execute("""
            SELECT
                soi.product_id,
                SUM(soi.quantity) AS quantity,
                ii.item_id
            FROM sales_order_items soi
            JOIN inventory_items ii
                ON ii.product_id = soi.product_id
            WHERE soi.order_id = %s
              AND ii.item_type = 'finished_good'
            GROUP BY soi.product_id, ii.item_id
            ORDER BY ii.item_id
        """, (order_id,))

        items = cursor.fetchall()

        if not items:
            raise ValueError("No finished goods inventory found.")

        for item in items:

            # Lock inventory item to prevent concurrent dispatches
            cursor.execute("""
                SELECT item_id
                FROM inventory_items
                WHERE item_id = %s
                FOR UPDATE
            """, (item["item_id"],))

            if not cursor.fetchone():
                raise ValueError("Inventory item not found.")

            # Calculate available stock
            cursor.execute("""
                SELECT COALESCE(
                    SUM(quantity_in - quantity_out), 0
                ) AS stock
                FROM stock_ledger
                WHERE item_id = %s
            """, (item["item_id"],))

            stock = Decimal(str(cursor.fetchone()["stock"]))
            required = Decimal(str(item["quantity"]))

            if required <= 0:
                raise ValueError("Invalid dispatch quantity.")

            if stock < required:
                raise ValueError(
                    "Insufficient stock for product ID "
                    + str(item["product_id"])
                )

            # Record stock deduction
            cursor.execute("""
                INSERT INTO stock_ledger (
                    item_id,
                    transaction_type,
                    quantity_in,
                    quantity_out,
                    unit_cost,
                    source_type,
                    source_id,
                    created_by
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            """, (
                item["item_id"],
                "dispatch",
                0,
                required,
                0,
                "sales_order",
                order_id,
                session.get("user_id")
            ))

        # Update order status
        cursor.execute("""
            UPDATE sales_orders
            SET status = 'dispatched'
            WHERE order_id = %s
        """, (order_id,))

        conn.commit()

        flash("Order dispatched successfully!", "success")

    except ValueError as e:
        conn.rollback()
        flash(str(e), "danger")

    except Exception:
        conn.rollback()
        raise

    finally:
        cursor.close()
        conn.close()

    return redirect(url_for("sales.orders"))

# ==========================================
# RECORD PAYMENT
# ==========================================

@billing.route("/payment/<int:invoice_id>", methods=["POST"])
def record_payment(invoice_id):

    if session.get("role", "").lower() != "accountant":
        abort(403)

    conn = get_db()
    cursor = conn.cursor(dictionary=True)

    try:
        conn.start_transaction()

        try:
            amount = Decimal(request.form["amount"])
        except (InvalidOperation, KeyError):
            raise ValueError("Enter a valid payment amount.")

        if not amount.is_finite():
            raise ValueError("Invalid payment amount.")

        cursor.execute("""
            SELECT total_amount
            FROM invoices
            WHERE invoice_id = %s
            FOR UPDATE
        """, (invoice_id,))

        invoice = cursor.fetchone()

        if not invoice:
            raise ValueError("Invoice not found.")

        cursor.execute("""
            SELECT COALESCE(SUM(amount), 0) AS paid
            FROM payments
            WHERE invoice_id = %s
        """, (invoice_id,))

        paid = Decimal(str(cursor.fetchone()["paid"]))

        balance = Decimal(str(invoice["total_amount"])) - paid

        if amount <= 0 or amount > balance:
            raise ValueError("Invalid payment amount.")

        cursor.execute("""
            INSERT INTO payments (invoice_id, amount)
            VALUES (%s, %s)
        """, (invoice_id, amount))

        conn.commit()

        flash("Payment recorded successfully!", "success")

    except ValueError as e:
        conn.rollback()
        flash(str(e), "danger")

    except Exception:
        conn.rollback()
        raise

    finally:
        cursor.close()
        conn.close()

    return redirect(url_for("sales.orders"))
