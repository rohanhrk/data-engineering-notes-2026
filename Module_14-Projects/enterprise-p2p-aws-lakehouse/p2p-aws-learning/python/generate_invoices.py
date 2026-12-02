
from datetime import date, timedelta
from decimal import Decimal

from db_connection import get_connection


po_id = int(input("Enter generated PO ID: "))

if po_id <= 103:
    raise ValueError("Select a newly generated purchase order.")

with get_connection() as conn:
    with conn.cursor() as cur:

        cur.execute("""
            SELECT COALESCE(
                SUM(gr.received_quantity * pl.unit_price), 0
            )
            FROM p2p.goods_receipts gr
            INNER JOIN p2p.purchase_order_lines pl
                ON gr.po_line_id = pl.po_line_id
            INNER JOIN p2p.purchase_order_headers ph
                ON pl.po_id = ph.po_id
            WHERE pl.po_id = %s
                AND ph.status = 'APPROVED'
                AND gr.receipt_date <= CURRENT_DATE;
        """, (po_id,))

        received_value = cur.fetchone()[0]

        cur.execute("""
            SELECT COALESCE(SUM(invoice_amount), 0)
            FROM p2p.invoices
            WHERE po_id = %s;
        """, (po_id,))

        already_invoiced = cur.fetchone()[0]

        available_amount = received_value - already_invoiced

        print("Received value:", received_value)
        print("Already invoiced:", already_invoiced)
        print("Available to invoice:", available_amount)

        if available_amount > 0:

            cur.execute("""
                SELECT COALESCE(MAX(invoice_id), 0) + 1
                FROM p2p.invoices;
            """)

            invoice_id = cur.fetchone()[0]

            invoice_number = f"INV-GEN-{invoice_id}"

            invoice_date = date.today()

            due_date = invoice_date + timedelta(days=30)

            invoice_amount = available_amount.quantize(
                Decimal("0.01")
            )

            cur.execute("""
                INSERT INTO p2p.invoices (
                    invoice_id,
                    invoice_number,
                    po_id,
                    invoice_date,
                    invoice_amount,
                    due_date
                )
                VALUES (%s, %s, %s, %s, %s, %s);
            """, (
                invoice_id,
                invoice_number,
                po_id,
                invoice_date,
                invoice_amount,
                due_date
            ))

            print("Invoice generated:", invoice_number)
            print("Invoice amount:", invoice_amount)

        else:
            print("No additional amount available to invoice.")

print("Transaction completed.")
