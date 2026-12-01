
BEGIN;

UPDATE p2p.purchase_order_lines pl
SET item_id = i.item_id
FROM p2p.items i
WHERE pl.item_name = i.item_name
    AND pl.item_id IS NULL;

COMMIT;
