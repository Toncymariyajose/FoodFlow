from database import get_db
from werkzeug.security import generate_password_hash


PASSWORD = "FoodFlow@123"


def create_users(cursor):

    users = [
        ("FoodFlow Admin", "admin@foodflow.com", "admin"),
        ("Salesman A", "salesa@foodflow.com", "salesman"),
        ("Salesman B", "salesb@foodflow.com", "salesman"),
        ("Production Supervisor", "production@foodflow.com", "production"),
        ("Accountant", "accountant@foodflow.com", "accountant"),
        ("Factory Owner", "owner@foodflow.com", "owner")
    ]

    password_hash = generate_password_hash(PASSWORD)

    for name, email, role in users:

        cursor.execute(
            """
            INSERT INTO users
            (full_name, email, password_hash, role)
            VALUES (%s, %s, %s, %s)
            ON DUPLICATE KEY UPDATE
                full_name = VALUES(full_name),
                role = VALUES(role)
            """,
            (name, email, password_hash, role)
        )

    print("Users created.")


def create_customers(cursor):

    customers = [
        (
            "Retailer A",
            "retailer",
            "33AAAAA0000A1Z5",
            "Tamil Nadu",
            "33"
        ),
        (
            "Distributor B",
            "distributor",
            "29BBBBB0000B1Z5",
            "Karnataka",
            "29"
        )
    ]

    for customer in customers:

        cursor.execute(
            """
            INSERT IGNORE INTO customers
            (
                customer_name,
                customer_type,
                gstin,
                state,
                state_code
            )
            VALUES (%s, %s, %s, %s, %s)
            """,
            customer
        )

    print("Customers created.")


def create_suppliers(cursor):

    cursor.execute(
        """
        INSERT INTO suppliers (supplier_name, state)
        SELECT 'Supplier A', 'Tamil Nadu'
        WHERE NOT EXISTS (
            SELECT 1 FROM suppliers
            WHERE supplier_name = 'Supplier A'
        )
        """
    )

    print("Suppliers created.")


def create_products(cursor):

    cursor.execute(
        """
        INSERT INTO products
        (
            product_name,
            pack_size_g,
            selling_price,
            gst_rate,
            hsn_code
        )
        VALUES (%s, %s, %s, %s, %s)
        ON DUPLICATE KEY UPDATE
            selling_price = VALUES(selling_price),
            gst_rate = VALUES(gst_rate)
        """,
        ("Murukku", 200, 50.00, 5.00, None)
    )

    cursor.execute(
        """
        SELECT product_id
        FROM products
        WHERE product_name = 'Murukku'
        AND pack_size_g = 200
        """
    )

    return cursor.fetchone()[0]


def create_inventory_items(cursor, product_id):

    items = [
        ("Flour", "raw_material", "kg"),
        ("Cooking oil", "raw_material", "litre"),
        ("Salt and spice mix", "raw_material", "kg"),
        ("200 g pouch", "packaging", "piece"),
        ("Carton", "packaging", "piece")
    ]

    for item in items:

        cursor.execute(
            """
            INSERT IGNORE INTO inventory_items
            (item_name, item_type, base_unit)
            VALUES (%s, %s, %s)
            """,
            item
        )

    cursor.execute(
        """
        INSERT IGNORE INTO inventory_items
        (item_name, item_type, base_unit, product_id)
        VALUES (
            'Murukku 200 g',
            'finished_good',
            'packet',
            %s
        )
        """,
        (product_id,)
    )

    print("Inventory items created.")


def create_bom(cursor, product_id):

    cursor.execute(
        """
        INSERT IGNORE INTO bom
        (
            product_id,
            version_no,
            batch_size,
            expected_output
        )
        VALUES (%s, 1, 1, 200)
        """,
        (product_id,)
    )

    cursor.execute(
        """
        SELECT bom_id
        FROM bom
        WHERE product_id = %s
        AND version_no = 1
        """,
        (product_id,)
    )

    bom_id = cursor.fetchone()[0]

    bom_items = [
        ("Flour", 40, "kg"),
        ("Cooking oil", 10, "litre"),
        ("Salt and spice mix", 1.2, "kg"),
        ("200 g pouch", 200, "piece"),
        ("Carton", 10, "piece")
    ]

    for name, quantity, unit in bom_items:

        cursor.execute(
            """
            SELECT item_id
            FROM inventory_items
            WHERE item_name = %s
            """,
            (name,)
        )

        item_id = cursor.fetchone()[0]

        cursor.execute(
            """
            INSERT IGNORE INTO bom_items
            (
                bom_id,
                item_id,
                quantity_required,
                unit
            )
            VALUES (%s, %s, %s, %s)
            """,
            (bom_id, item_id, quantity, unit)
        )

    print("BOM created.")


def main():

    connection = get_db()

    cursor = connection.cursor()

    try:

        create_users(cursor)

        create_customers(cursor)

        create_suppliers(cursor)

        product_id = create_products(cursor)

        create_inventory_items(cursor, product_id)

        create_bom(cursor, product_id)

        connection.commit()

        print("\nFoodFlow seed completed successfully!")

    except Exception as error:

        connection.rollback()

        print("Seed error:", error)

        raise

    finally:

        cursor.close()

        connection.close()


if __name__ == "__main__":

    main()