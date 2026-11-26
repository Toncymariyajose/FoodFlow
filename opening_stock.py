from decimal import Decimal
from database import get_db

OPENING = [
    ("Flour", "100"),
    ("Cooking oil", "30"),
    ("Salt and spice mix", "5"),
    ("200 g pouch", "500"),
    ("Carton", "30"),
    ("Murukku 200 g", "50"),
]

conn = get_db()
cur = conn.cursor()

try:
    cur.execute("""
        SELECT user_id FROM users
        WHERE email = %s
    """, ("admin@foodflow.com",))

    user = cur.fetchone()
    if not user:
        raise ValueError("Run seed.py first.")

    admin_id = user[0]

    for name, quantity in OPENING:
        cur.execute("""
            SELECT item_id FROM inventory_items
            WHERE item_name = %s
            FOR UPDATE
        """, (name,))

        item = cur.fetchone()
        if not item:
            raise ValueError(f"Missing item: {name}")

        item_id = item[0]

        cur.execute("""
            SELECT ledger_id FROM stock_ledger
            WHERE item_id = %s
              AND source_type = 'OPENING'
        """, (item_id,))

        if cur.fetchone():
            print(f"Opening stock already exists: {name}")
            continue

        cur.execute("""
            INSERT INTO stock_ledger
            (item_id, transaction_type, quantity_in,
             quantity_out, unit_cost, source_type,
             source_id, created_by)
            VALUES (%s, 'OPENING', %s, 0, 0,
                    'OPENING', %s, %s)
        """, (
            item_id,
            Decimal(quantity),
            item_id,
            admin_id
        ))

    conn.commit()
    print("Opening stock recorded successfully.")

except Exception as error:
    conn.rollback()
    print("Error:", error)

finally:
    cur.close()
    conn.close()