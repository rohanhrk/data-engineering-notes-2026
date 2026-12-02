import random
from datetime import date
from decimal import Decimal

from db_connection import get_connection

with get_connection() as conn:
    with conn.cursor() as cur:
        cur.execute("""
            SELECT supplier_id
            FROM p2p.suppliers
            ORDER BY supplier_id;
        """)

        suppliers = cur.fetchall()

        cur.execute("""
            SELECT department_id
            FROM p2p.departments
            ORDER BY department_id;
        """)

        departments = cur.fetchall()

        cur.execute("""
            SELECT item_id, item_name
            FROM p2p.items
            ORDER BY item_id;
        """)

        items = cur.fetchall()

        print("Suppliers:", suppliers)
        print("Departments:", departments)
        print("Items:", items)

        cur.execute("""
            SELECT COALESCE(MAX(po_id), 0) + 1
            FROM p2p.purchase_order_headers;
        """)

        po_id = cur.fetchone()[0]

        cur.execute("""
            SELECT COALESCE(MAX(po_line_id), 0) + 1
            FROM p2p.purchase_order_lines;
        """)

        po_line_id = cur.fetchone()[0]

        supplier_id = random.choice(suppliers)[0]
        department_id = random.choice(departments)[0]

        order_date = date.today()
        status = "APPROVED"

        print("New PO ID:", po_id)
        print("Starting PO Line ID:", po_line_id)
        print("Supplier ID:", supplier_id)
        print("Department ID:", department_id)
        print("Order Date:", order_date)

        item_prices = {
            1: Decimal("35000.00"),
            2: Decimal("5000.00"),
            3: Decimal("1000.00"),
            4: Decimal("30000.00"),
            5: Decimal("15000.00"),
            6: Decimal("5000.00")
        }

        number_of_lines = random.randint(1, 3)
        selected_items = random.sample(items, number_of_lines)
        purchase_order_lines = []
        total_amount = Decimal("0.00")

        for line_number, item in enumerate(selected_items, start=1):

            item_id, item_name = item
            quantity = random.randint(1, 5)
            unit_price = item_prices[item_id]
            line_amount = quantity * unit_price
            total_amount += line_amount

            purchase_order_lines.append(
                (
                    po_line_id,
                    po_id,
                    line_number,
                    item_name,
                    quantity,
                    unit_price,
                    item_id
                )
            )
            po_line_id += 1

        print("Purchase Order Lines:")

        for line in purchase_order_lines:
            print(line)

        print("Total Purchase Order Amount:", total_amount)

        cur.execute("""
        INSERT INTO p2p.purchase_order_headers (
            po_id,
            supplier_id,
            department_id,
            order_date,
            total_amount,
            status
        )
            VALUES (%s, %s, %s, %s, %s, %s);
        """, (
            po_id,
            supplier_id,
            department_id,
            order_date,
            total_amount,
            status
        ))

        print("Purchase order header inserted.")

        cur.executemany("""
        INSERT INTO p2p.purchase_order_lines (
            po_line_id,
            po_id,
            line_number,
            item_name,
            quantity,
            unit_price,
            item_id
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s);
        """, purchase_order_lines)

        print("Purchase order lines inserted.")

print("Transaction completed successfully.")