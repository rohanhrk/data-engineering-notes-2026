
INSERT INTO p2p.payments (
    payment_id,
    invoice_id,
    payment_date,
    payment_amount,
    payment_method
)
VALUES
    (7001, 6001, '2026-11-28',
     20000.00, 'BANK_TRANSFER'),

    (7002, 6001, '2026-11-29',
     10000.00, 'BANK_TRANSFER'),

    (7003, 6002, '2026-11-30',
     10000.00, 'BANK_TRANSFER'),

    (7004, 6003, '2026-11-30',
     25000.00, 'CHEQUE');
