SELECT
    'purchase_order_headers' AS dataset,
    COUNT(*) AS row_count,
    SUM(total_amount) AS total_value
FROM p2p.purchase_order_headers

UNION ALL

SELECT
    'purchase_order_lines',
    COUNT(*),
    SUM(quantity * unit_price)
FROM p2p.purchase_order_lines

UNION ALL

SELECT
    'invoices',
    COUNT(*),
    SUM(invoice_amount)
FROM p2p.invoices

UNION ALL

SELECT
    'payments',
    COUNT(*),
    SUM(payment_amount)
FROM p2p.payments

UNION ALL

SELECT
    'purchase_orders',
    COUNT(*),
    SUM(total_amount)
FROM p2p.purchase_orders

ORDER BY dataset;