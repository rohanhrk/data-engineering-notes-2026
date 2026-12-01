
-- Check 1: Master and transactional record counts

SELECT 'suppliers' AS table_name,
       COUNT(*) AS record_count
FROM p2p.suppliers

UNION ALL

SELECT 'items', COUNT(*)
FROM p2p.items

UNION ALL

SELECT 'departments', COUNT(*)
FROM p2p.departments

UNION ALL

SELECT 'purchase_order_headers', COUNT(*)
FROM p2p.purchase_order_headers

UNION ALL

SELECT 'purchase_order_lines', COUNT(*)
FROM p2p.purchase_order_lines;


-- Check 2: Invalid item references

SELECT pl.*
FROM p2p.purchase_order_lines pl
LEFT JOIN p2p.items i
    ON pl.item_id = i.item_id
WHERE i.item_id IS NULL;


-- Check 3: Invalid department references

SELECT ph.*
FROM p2p.purchase_order_headers ph
LEFT JOIN p2p.departments d
    ON ph.department_id = d.department_id
WHERE d.department_id IS NULL;


-- Check 4: Financial total comparison

SELECT
    (SELECT SUM(total_amount)
     FROM p2p.purchase_order_headers) AS header_total,

    (SELECT SUM(quantity * unit_price)
     FROM p2p.purchase_order_lines) AS line_total;


SELECT d.department_name, i.item_category, COALESCE(SUM(pl.quantity * pl.unit_price), 0) AS total_order_value
FROM p2p.purchase_order_lines pl
INNER JOIN p2p.items i
    ON pl.item_id = i.item_id
INNER JOIN p2p.purchase_order_headers ph
    ON pl.po_id = ph.po_id
INNER JOIN p2p.departments d
    ON ph.department_id = d.department_id
GROUP BY d.department_name, i.item_category
ORDER BY d.department_name, i.item_category;