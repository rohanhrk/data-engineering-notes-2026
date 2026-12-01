-- Check 1: Record count
SELECT COUNT(*) AS total_items
FROM p2p.items;

-- Check 2: Duplicate business keys
SELECT
    item_code,
    COUNT(*) AS duplicate_count
FROM p2p.items
GROUP BY item_code
HAVING COUNT(*) > 1;

-- Check 3: Missing or ambiguous item mappings
SELECT
    pl.po_line_id,
    pl.item_name,
    COUNT(i.item_id) AS matching_items
FROM p2p.purchase_order_lines pl
LEFT JOIN p2p.items i
    ON pl.item_name = i.item_name
GROUP BY pl.po_line_id, pl.item_name
HAVING COUNT(i.item_id) <> 1;


SELECT
    i.item_code, i.item_name, COALESCE(SUM(pl.quantity * pl.unit_price), 0) AS total_order_value
FROM p2p.items i
LEFT JOIN p2p.purchase_order_lines pl
    ON pl.item_name = i.item_name
GROUP BY i.item_code, i.item_name