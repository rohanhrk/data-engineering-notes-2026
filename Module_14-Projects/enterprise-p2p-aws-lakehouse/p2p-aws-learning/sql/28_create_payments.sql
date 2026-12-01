
CREATE TABLE p2p.payments (
    payment_id INTEGER PRIMARY KEY,
    invoice_id INTEGER NOT NULL,
    payment_date DATE NOT NULL,
    payment_amount NUMERIC(12,2) NOT NULL
        CHECK (payment_amount > 0),

    payment_method VARCHAR(20) NOT NULL
        CHECK (payment_method IN (
            'BANK_TRANSFER',
            'CHEQUE',
            'CARD'
        )),

    FOREIGN KEY (invoice_id)
        REFERENCES p2p.invoices(invoice_id)
        ON DELETE RESTRICT
);
