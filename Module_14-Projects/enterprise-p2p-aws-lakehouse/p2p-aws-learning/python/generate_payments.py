
import random
from datetime import date
from decimal import Decimal

from db_connection import get_connection


po_id = int(input("Enter generated PO ID: "))

if po_id <= 103:
    raise ValueError("Select a newly generated purchase order.")

with get_connection() as conn:
    with conn.cursor() as cur:
        cur.execute("""
            SELECT
                i.invoice_id,
                i.invoice_amount,
                COALESCE(SUM(p.payment_amount), 0)
                    AS already_paid
            FROM p2p.invoices i
            LEFT JOIN p2p.payments p
                ON i.invoice_id = p.invoice_id
            WHERE i.po_id = %s
                AND i.invoice_date <= CURRENT_DATE
            GROUP BY i.invoice_id, i.invoice_amount
            ORDER BY i.invoice_id;
        """, (po_id,))

        invoices = cur.fetchall()

        print("Invoices:", invoices)

        cur.execute("""
            SELECT COALESCE(MAX(payment_id), 0) + 1
            FROM p2p.payments;
        """)

        payment_id = cur.fetchone()[0]

        payments = []

        payment_percentages = [
            Decimal("0.00"),
            Decimal("0.25"),
            Decimal("0.50"),
            Decimal("0.75"),
            Decimal("1.00")
        ]

        for invoice_id, invoice_amount, already_paid in invoices:

            outstanding_amount = invoice_amount - already_paid

            if outstanding_amount <= 0:
                continue

            percentage = random.choice(payment_percentages)

            payment_amount = (
                outstanding_amount * percentage
            ).quantize(Decimal("0.01"))

            if payment_amount <= 0:
                continue

            payment_method = random.choice([
                "BANK_TRANSFER",
                "CHEQUE",
                "CARD"
            ])

            payments.append((
                payment_id,
                invoice_id,
                date.today(),
                payment_amount,
                payment_method
            ))

            payment_id += 1

        print("Generated payments:", payments)
        if payments:
            cur.executemany("""
                INSERT INTO p2p.payments (
                    payment_id,
                    invoice_id,
                    payment_date,
                    payment_amount,
                    payment_method
                )
                VALUES (%s, %s, %s, %s, %s);
            """, payments)

print(f"Transaction completed. Payments inserted: {len(payments)}")
