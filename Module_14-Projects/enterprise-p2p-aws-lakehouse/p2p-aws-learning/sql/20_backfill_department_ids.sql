
BEGIN;

UPDATE p2p.purchase_order_headers
SET department_id = CASE
    WHEN po_id = 100 THEN 1
    WHEN po_id = 102 THEN 2
    WHEN po_id = 103 THEN 4
END
WHERE po_id IN (100, 102, 103)
    AND department_id IS NULL;

COMMIT;
