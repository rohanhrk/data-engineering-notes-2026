
CREATE TABLE p2p.invoices (
    invoice_id INTEGER PRIMARY KEY,
    invoice_number VARCHAR(30) NOT NULL UNIQUE,
    po_id INTEGER NOT NULL,
    invoice_date DATE NOT NULL,
    invoice_amount NUMERIC(12,2) NOT NULL
        CHECK (invoice_amount > 0),
    due_date DATE NOT NULL,

    CHECK (due_date >= invoice_date),

    FOREIGN KEY (po_id)
        REFERENCES p2p.purchase_order_headers(po_id)
        ON DELETE RESTRICT
);
