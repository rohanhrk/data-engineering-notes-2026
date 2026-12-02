import random
from datetime import date

from db_connection import get_connection

po_id = int(input("Enter generated PO ID: "))

if po_id <= 103:
    raise ValueError("Select a newly generated purchase order.")

with get_connection() as conn:
    with conn.cursor() as cur:
        cur.execute(
        """
            SELECT
                pl.po_line_id,
                pl.quantity,
                COALESCE(SUM(gr.received_quantity), 0)
                    AS already_received
            FROM p2p.purchase_order_lines pl
            INNER JOIN p2p.purchase_order_headers ph
                ON pl.po_id = ph.po_id
            LEFT JOIN p2p.goods_receipts gr
                ON pl.po_line_id = gr.po_line_id
            WHERE pl.po_id = %s
                AND ph.status = 'APPROVED'
                AND ph.order_date <= CURRENT_DATE
            GROUP BY pl.po_line_id, pl.quantity
            ORDER BY pl.po_line_id;
        """, (po_id,)
        )

        po_lines = cur.fetchall()

        if not po_lines:
            raise ValueError("No eligible purchase order lines found.")
        print("Purchase order lines:", po_lines)

        cur.execute("""
            SELECT COALESCE(MAX(receipt_id), 0) + 1
            FROM p2p.goods_receipts;
        """)

        receipt_id = cur.fetchone()[0]

        receipts = []

        for po_line_id, ordered_qty, already_received in po_lines:

            pending_qty = ordered_qty - already_received

            if pending_qty <= 0:
                continue

            received_qty = random.randint(1, pending_qty)

            receipts.append((
                receipt_id,
                po_line_id,
                date.today(),
                received_qty
            ))

            receipt_id += 1

        print("Generated receipts:", receipts)

        if receipts:
            cur.executemany("""
                INSERT INTO p2p.goods_receipts (
                    receipt_id,
                    po_line_id,
                    receipt_date,
                    received_quantity
                )
                VALUES (%s, %s, %s, %s);
            """, receipts)

print(f"Transaction completed. Receipts inserted: {len(receipts)}")
