
-- Check 1: Missing or incorrect item mappings
SELECT pl.*
FROM p2p.purchase_order_lines pl
LEFT JOIN p2p.items i
    ON pl.item_id = i.item_id
WHERE i.item_id IS NULL
    OR pl.item_name IS DISTINCT FROM i.item_name;


-- Check 2: Missing or invalid department IDs
SELECT ph.*
FROM p2p.purchase_order_headers ph
LEFT JOIN p2p.departments d
    ON ph.department_id = d.department_id
WHERE d.department_id IS NULL;


-- Check 3: Preserve header count and financial total
SELECT
    COUNT(*) AS total_headers,
    SUM(total_amount) AS header_total
FROM p2p.purchase_order_headers;


-- Check 4: Preserve line count and financial total
SELECT
    COUNT(*) AS total_lines,
    SUM(quantity * unit_price) AS line_total
FROM p2p.purchase_order_lines;
