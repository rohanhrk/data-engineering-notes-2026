import random
import argparse

from datetime import date, timedelta
from decimal import Decimal

from db_connection import get_connection

ITEM_PRICES = {
    1: Decimal("35000.00"),
    2: Decimal("5000.00"),
    3: Decimal("1000.00"),
    4: Decimal("30000.00"),
    5: Decimal("15000.00"),
    6: Decimal("5000.00")
}

PAYMENT_PERCENTAGES = [
    Decimal("0.00"),
    Decimal("0.25"),
    Decimal("0.50"),
    Decimal("0.75"),
    Decimal("1.00")
]

PAYMENT_METHODS = [
    "BANK_TRANSFER",
    "CHEQUE",
    "CARD"
]

def load_master_data(cur):

    cur.execute("""
        SELECT supplier_id
        FROM p2p.suppliers
        ORDER BY supplier_id;
    """)

    suppliers = [
        row[0] for row in cur.fetchall()
    ]

    cur.execute("""
        SELECT department_id
        FROM p2p.departments
        ORDER BY department_id;
    """)

    departments = [
        row[0] for row in cur.fetchall()
    ]

    cur.execute("""
        SELECT item_id, item_name
        FROM p2p.items
        ORDER BY item_id;
    """)

    items = cur.fetchall()

    if not suppliers or not departments or not items:
        raise ValueError("Required master data is missing.")

    return suppliers, departments, items

def get_next_ids(cur):

    cur.execute("""
        SELECT
            (
                SELECT COALESCE(MAX(po_id), 0) + 1
                FROM p2p.purchase_order_headers
            ),
            (
                SELECT COALESCE(MAX(po_line_id), 0) + 1
                FROM p2p.purchase_order_lines
            ),
            (
                SELECT COALESCE(MAX(receipt_id), 0) + 1
                FROM p2p.goods_receipts
            ),
            (
                SELECT COALESCE(MAX(invoice_id), 0) + 1
                FROM p2p.invoices
            ),
            (
                SELECT COALESCE(MAX(payment_id), 0) + 1
                FROM p2p.payments
            );
    """)

    po_id, line_id, receipt_id, invoice_id, payment_id = (cur.fetchone())

    return {
        "po": po_id,
        "line": line_id,
        "receipt": receipt_id,
        "invoice": invoice_id,
        "payment": payment_id
    }

def generate_batch(
    num_orders,
    suppliers,
    departments,
    items,
    ids,
    rng
):

    batch = {
        "headers": [],
        "lines": [],
        "receipts": [],
        "invoices": [],
        "payments": []
    }

    today = date.today()

    for _ in range(num_orders):

        po_id = ids["po"]
        ids["po"] += 1

        supplier_id = rng.choice(suppliers)
        department_id = rng.choice(departments)

        order_date = today - timedelta(
            days=rng.randint(0, 30)
        )

        number_of_lines = rng.randint(
            1, min(3, len(items))
        )

        selected_items = rng.sample(
            items, number_of_lines
        )

        total_amount = Decimal("0.00")
        received_value = Decimal("0.00")

        for line_number, item in enumerate(selected_items, start=1):
            item_id, item_name = item

            po_line_id = ids["line"]
            ids["line"] += 1

            quantity = rng.randint(1, 5)
            unit_price = ITEM_PRICES[item_id]

            total_amount += quantity * unit_price

            batch["lines"].append((
                po_line_id,
                po_id,
                line_number,
                item_name,
                quantity,
                unit_price,
                item_id
            ))

            received_qty = rng.randint(0, quantity)

            if received_qty > 0:

                receipt_id = ids["receipt"]
                ids["receipt"] += 1

                batch["receipts"].append((
                    receipt_id,
                    po_line_id,
                    today,
                    received_qty
                ))

                received_value += (
                    received_qty * unit_price
                )

        batch["headers"].append((
            po_id,
            supplier_id,
            department_id,
            order_date,
            total_amount,
            "APPROVED"
        ))

        if received_value > 0:

            invoice_id = ids["invoice"]
            ids["invoice"] += 1

            invoice_amount = received_value.quantize(
                Decimal("0.01")
            )

            invoice_date = today
            due_date = invoice_date + timedelta(days=30)

            batch["invoices"].append((
                invoice_id,
                f"INV-GEN-{invoice_id}",
                po_id,
                invoice_date,
                invoice_amount,
                due_date
            ))

            percentage = rng.choice(
                PAYMENT_PERCENTAGES
            )

            payment_amount = (
                invoice_amount * percentage
            ).quantize(Decimal("0.01"))

            if payment_amount > 0:

                payment_id = ids["payment"]
                ids["payment"] += 1

                batch["payments"].append((
                    payment_id,
                    invoice_id,
                    today,
                    payment_amount,
                    rng.choice(PAYMENT_METHODS)
                ))
    return batch


def insert_batch(cur, batch):

    cur.executemany("""
        INSERT INTO p2p.purchase_order_headers (
            po_id,
            supplier_id,
            department_id,
            order_date,
            total_amount,
            status
        )
        VALUES (%s, %s, %s, %s, %s, %s);
    """, batch["headers"])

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
    """, batch["lines"])

    if batch["receipts"]:
        cur.executemany("""
            INSERT INTO p2p.goods_receipts (
                receipt_id,
                po_line_id,
                receipt_date,
                received_quantity
            )
            VALUES (%s, %s, %s, %s);
        """, batch["receipts"])

    if batch["invoices"]:
        cur.executemany("""
            INSERT INTO p2p.invoices (
                invoice_id,
                invoice_number,
                po_id,
                invoice_date,
                invoice_amount,
                due_date
            )
            VALUES (%s, %s, %s, %s, %s, %s);
        """, batch["invoices"])

    if batch["payments"]:
        cur.executemany("""
            INSERT INTO p2p.payments (
                payment_id,
                invoice_id,
                payment_date,
                payment_amount,
                payment_method
            )
            VALUES (%s, %s, %s, %s, %s);
        """, batch["payments"])



def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--count",
        type=int,
        default=10
    )

    parser.add_argument(
        "--seed",
        type=int,
        default=42
    )

    parser.add_argument(
        "--test-rollback",
        action="store_true"
    )

    args = parser.parse_args()

    if args.count <= 0:
        parser.error("Count must be greater than zero.")

    rng = random.Random(args.seed)

    try:

        with get_connection() as conn:
            with conn.cursor() as cur:

                suppliers, departments, items = (
                    load_master_data(cur)
                )

                ids = get_next_ids(cur)

                batch = generate_batch(
                    args.count,
                    suppliers,
                    departments,
                    items,
                    ids,
                    rng
                )

                print("Generated batch:")

                for table, records in batch.items():
                    print(f"{table}: {len(records)}")

                insert_batch(cur, batch)

                if args.test_rollback:
                    raise RuntimeError(
                        "Intentional rollback test."
                    )

        print("Transaction committed successfully.")

        print(
            "Generated PO IDs:",
            [row[0] for row in batch["headers"]]
        )

    except Exception as error:

        print(f"Batch execution failed: {error}")

        raise


if __name__ == "__main__":
    main()





