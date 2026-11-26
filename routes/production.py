from decimal import Decimal, InvalidOperation
from flask import (
    Blueprint, render_template, request,
    redirect, url_for, session, flash, abort
)
from database import get_db

production = Blueprint("production", __name__)


@production.route("/production", methods=["GET", "POST"])
def run():

    if session.get("role") not in ("admin", "production"):
        abort(403)

    conn = get_db()
    cur = conn.cursor(dictionary=True)

    try:
        if request.method == "POST":

            try:
                batches = int(request.form["batches"])
                output = int(request.form["actual_output"])

                if batches <= 0 or output < 0:
                    raise ValueError("Invalid batch or output")

                # Lock BOM and inventory rows
                cur.execute("""
                    SELECT b.bom_id, b.product_id,
                           b.expected_output
                    FROM bom b
                    WHERE b.bom_id = %s
                      AND b.is_active = TRUE
                    FOR UPDATE
                """, (request.form["bom_id"],))

                bom = cur.fetchone()

                if not bom:
                    raise ValueError("BOM not found")

                cur.execute("""
                    SELECT bi.item_id, bi.quantity_required,
                           i.item_name
                    FROM bom_items bi
                    JOIN inventory_items i
                      ON i.item_id = bi.item_id
                    WHERE bi.bom_id = %s
                    ORDER BY bi.item_id
                    FOR UPDATE
                """, (bom["bom_id"],))

                materials = cur.fetchall()

                cur.execute("""
                    SELECT item_id
                    FROM inventory_items
                    WHERE product_id = %s
                      AND item_type = 'finished_good'
                    FOR UPDATE
                """, (bom["product_id"],))

                finished = cur.fetchone()

                if not finished or not materials:
                    raise ValueError("Missing BOM or finished item")

                expected = bom["expected_output"] * batches

                yield_var = (
                    Decimal(output - expected)
                    * 100 / Decimal(expected)
                )

                cur.execute("""
                    INSERT INTO production_runs
                    (bom_id, product_id, batches,
                     expected_output, actual_output,
                     yield_variance, created_by)
                    VALUES (%s,%s,%s,%s,%s,%s,%s)
                """, (
                    bom["bom_id"], bom["product_id"],
                    batches, expected, output,
                    yield_var, session["user_id"]
                ))

                run_id = cur.lastrowid

                for item in materials:

                    planned = item["quantity_required"] * batches
                    actual = Decimal(
                        request.form[f"qty_{item['item_id']}"]
                    )

                    if (
                        not actual.is_finite()
                        or actual < 0
                        or actual.as_tuple().exponent < -3
                    ):
                        raise ValueError("Invalid material quantity")

                    cur.execute("""
                        SELECT COALESCE(
                            SUM(quantity_in - quantity_out), 0
                        ) AS balance
                        FROM stock_ledger
                        WHERE item_id = %s
                    """, (item["item_id"],))

                    balance = cur.fetchone()["balance"]

                    if actual > balance:
                        raise ValueError(
                            f"Insufficient stock: {item['item_name']}"
                        )

                    variance = (
                        (actual - planned) * 100 / planned
                    )

                    cur.execute("""
                        INSERT INTO production_run_items
                        (run_id, item_id, planned_qty,
                         actual_qty, variance_pct)
                        VALUES (%s,%s,%s,%s,%s)
                    """, (
                        run_id, item["item_id"],
                        planned, actual, variance
                    ))

                    if actual > 0:
                        cur.execute("""
                            INSERT INTO stock_ledger
                            (item_id, transaction_type,
                             quantity_in, quantity_out,
                             source_type, source_id, created_by)
                            VALUES (%s,'PRODUCTION_ISSUE',
                                    0,%s,'PRODUCTION',%s,%s)
                        """, (
                            item["item_id"], actual,
                            run_id, session["user_id"]
                        ))

                if output > 0:
                    cur.execute("""
                        INSERT INTO stock_ledger
                        (item_id, transaction_type,
                         quantity_in, quantity_out,
                         source_type, source_id, created_by)
                        VALUES (%s,'PRODUCTION_OUTPUT',
                                %s,0,'PRODUCTION',%s,%s)
                    """, (
                        finished["item_id"], output,
                        run_id, session["user_id"]
                    ))

                conn.commit()

                flash(
                    f"Run {run_id} saved. "
                    f"Yield variance: {yield_var:.2f}%",
                    "success"
                )

                return redirect(url_for("production.run"))

            except (ValueError, KeyError, InvalidOperation) as e:
                conn.rollback()
                flash(str(e), "danger")

        cur.execute("""
            SELECT b.bom_id, b.expected_output,
                   p.product_name, p.pack_size_g
            FROM bom b
            JOIN products p
              ON p.product_id = b.product_id
            WHERE b.is_active = TRUE
        """)
        boms = cur.fetchall()

        cur.execute("""
            SELECT bi.bom_id, bi.item_id,
                   bi.quantity_required,
                   i.item_name, i.base_unit
            FROM bom_items bi
            JOIN inventory_items i
              ON i.item_id = bi.item_id
            ORDER BY bi.bom_id, bi.item_id
        """)
        items = cur.fetchall()

        return render_template(
            "production.html",
            boms=boms, items=items
        )

    finally:
        cur.close()
        conn.close()