
BEGIN;

-- Enforce item master relationship

ALTER TABLE p2p.purchase_order_lines
ADD CONSTRAINT fk_po_lines_item
FOREIGN KEY (item_id)
REFERENCES p2p.items (item_id)
ON DELETE RESTRICT;


-- Enforce department master relationship

ALTER TABLE p2p.purchase_order_headers
ADD CONSTRAINT fk_po_headers_department
FOREIGN KEY (department_id)
REFERENCES p2p.departments (department_id)
ON DELETE RESTRICT;


-- Make item_id mandatory

ALTER TABLE p2p.purchase_order_lines
ALTER COLUMN item_id SET NOT NULL;


-- Make department_id mandatory

ALTER TABLE p2p.purchase_order_headers
ALTER COLUMN department_id SET NOT NULL;

COMMIT;
