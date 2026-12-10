
\set ON_ERROR_STOP on

BEGIN;

-- 1. Create dedicated DMS user
CREATE ROLE p2p_replication
    WITH LOGIN
    NOSUPERUSER
    NOCREATEDB
    NOCREATEROLE
    INHERIT;

-- 2. Allow database connection
GRANT CONNECT ON DATABASE p2p_learning
TO p2p_replication;

-- 3. Allow schema access
GRANT USAGE ON SCHEMA p2p
TO p2p_replication;

-- 4. Allow reading approved datasets
GRANT SELECT ON TABLE
    p2p.departments,
    p2p.goods_reciepts,
    p2p.invoices,
    p2p.items,
    p2p.payments,
    p2p.purchase_order_headers,
    p2p.purchase_order_lines,
    p2p.suppliers
TO p2p_replication;

-- 5. Enable logical replication
GRANT rds_replication TO p2p_replication;

COMMIT;
