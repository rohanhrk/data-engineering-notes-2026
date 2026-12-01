-- check 1 - Record counts validation
SELECT 'goods_receipts' AS table_name,
       COUNT(*) AS record_count
FROM p2p.goods_receipts

UNION ALL

SELECT 'invoices', COUNT(*)
FROM p2p.invoices

UNION ALL

SELECT 'payments', COUNT(*)
FROM p2p.payments;

-- Check 2 - Over-received goods validation
SELECT
    pl.po_line_id,
    pl.quantity AS ordered_quantity,
    SUM(gr.received_quantity) AS received_quantity
FROM p2p.purchase_order_lines pl
INNER JOIN p2p.goods_receipts gr
    ON pl.po_line_id = gr.po_line_id
GROUP BY pl.po_line_id, pl.quantity
HAVING SUM(gr.received_quantity) > pl.quantity;

-- Check 3 — Over-invoicing detection
SELECT
    ph.po_id,
    ph.total_amount AS order_amount,
    SUM(i.invoice_amount) AS invoiced_amount
FROM p2p.purchase_order_headers ph
INNER JOIN p2p.invoices i
    ON ph.po_id = i.po_id
GROUP BY ph.po_id, ph.total_amount
HAVING SUM(i.invoice_amount) > ph.total_amount;

-- Check 4 — Overpayment detection
SELECT
    i.invoice_id,
    i.invoice_amount,
    SUM(p.payment_amount) AS paid_amount
FROM p2p.invoices i
INNER JOIN p2p.payments p
    ON i.invoice_id = p.invoice_id
GROUP BY i.invoice_id, i.invoice_amount
HAVING SUM(p.payment_amount) > i.invoice_amount;

-- Check 5 — Invalid transaction dates
-- Receipt before purchase order date

SELECT gr.receipt_id
FROM p2p.goods_receipts gr
INNER JOIN p2p.purchase_order_lines pl
    ON gr.po_line_id = pl.po_line_id
INNER JOIN p2p.purchase_order_headers ph
    ON pl.po_id = ph.po_id
WHERE gr.receipt_date < ph.order_date;


-- Invoice before purchase order date

SELECT i.invoice_id
FROM p2p.invoices i
INNER JOIN p2p.purchase_order_headers ph
    ON i.po_id = ph.po_id
WHERE i.invoice_date < ph.order_date;


-- Payment before invoice date

SELECT p.payment_id
FROM p2p.payments p
INNER JOIN p2p.invoices i
    ON p.invoice_id = i.invoice_id
WHERE p.payment_date < i.invoice_date;

WITH payment_totals AS (
    SELECT 
        invoice_id,
        SUM(payment_amount) AS total_paid
    FROM p2p.payments
    GROUP BY invoice_id
)

SELECT
    i.invoice_number,
    i.invoice_amount,
    COALESCE(pt.total_paid, 0) AS paid_amount,
    i.invoice_amount - COALESCE(pt.total_paid, 0) AS outstanding_amount,
    CASE
        WHEN COALESCE(pt.total_paid, 0) = 0 THEN 'UNPAID'
        WHEN COALESCE(pt.total_paid, 0) > i.invoice_amount THEN 'OVERPAID'
        WHEN COALESCE(pt.total_paid, 0) < i.invoice_amount THEN 'PARTIALLY_PAID'
        ELSE 'FULLY_PAID'
    END AS payment_status
FROM p2p.invoices i
LEFT JOIN payment_totals pt
    ON i.invoice_id = pt.invoice_id;
