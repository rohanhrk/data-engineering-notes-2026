CREATE TABLE p2p.goods_receipts (
    receipt_id INTEGER PRIMARY KEY,
    po_line_id INTEGER NOT NULL,
    receipt_date DATE NOT NULL,
    received_quantity INTEGER NOT NULL
        CHECK (received_quantity > 0),

    FOREIGN KEY (po_line_id)
        REFERENCES p2p.purchase_order_lines(po_line_id)
        ON DELETE RESTRICT
);