CREATE TABLE p2p.purchase_orders (
    po_id INTEGER PRIMARY KEY,
    supplier_id INTEGER NOT NULL,
    order_date DATE NOT NULL,
    total_amount NUMERIC(12,2) CHECK (total_amount > 0) NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'DRAFT',
    FOREIGN KEY (supplier_id)
        REFERENCES p2p.suppliers(supplier_id)
);


WITH total_line_amount_summary as (
    SELECT 
        po_id,
        SUM(quantity * unit_price) as total_line_amount
    FROM p2p.purchase_order_lines
    GROUP BY po_id
), financial_difference as (
    SELECT
        p.*,
        t.total_line_amount,
        p.total_amount - t.total_line_amount as fin_dif
    FROM p2p.purchase_order_headers p
    INNER JOIN total_line_amount_summary t
    ON p.po_id = t.po_id
)

SELECT
    *
FROM financial_difference
WHERE fin_dif = 0