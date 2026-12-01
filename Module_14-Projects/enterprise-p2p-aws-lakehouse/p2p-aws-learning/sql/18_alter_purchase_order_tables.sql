
BEGIN;

ALTER TABLE p2p.purchase_order_lines
ADD COLUMN item_id INTEGER;

ALTER TABLE p2p.purchase_order_headers
ADD COLUMN department_id INTEGER;

COMMIT;
