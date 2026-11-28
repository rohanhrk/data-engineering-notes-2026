-- ============================================================
-- 03. CREATE INTERNAL TABLES
-- This script demonstrates:
-- 1. Internal Redshift tables
-- 2. Distribution styles: KEY, ALL, EVEN, AUTO
-- 3. Distkey usage
-- 4. Sort keys
-- 5. Column encoding strategy
-- ============================================================

-- Encoding choices used in this script:
-- AZ64     : strong default for integer, numeric, date, and timestamp columns.
-- BYTEDICT : good for low-cardinality text columns with repeated values.
-- ZSTD     : strong general-purpose compression for higher-cardinality text columns.
-- RAW      : kept for simple boolean-style values where heavy compression is not necessary.
--
-- Core logic for table design:
-- 1. Small dimensions are replicated with DISTSTYLE ALL.
-- 2. Large fact tables are collocated with DISTKEY on order_id.
-- 3. Sort keys are chosen on commonly filtered columns.
-- 4. Encodings are selected based on data type and cardinality.

-- Small dimension table: DISTSTYLE ALL
-- Good for relatively small lookup tables used in many joins.
CREATE TABLE IF NOT EXISTS sales.customers (
    customer_id         INTEGER         ENCODE AZ64         NOT NULL,   -- Numeric identifier column.
    customer_name       VARCHAR(100)    ENCODE ZSTD         NOT NULL,   -- Higher-cardinality descriptive text.
    email               VARCHAR(150)    ENCODE ZSTD         NOT NULL,   -- Mostly unique values compress well with ZSTD.
    city                VARCHAR(80)     ENCODE ZSTD,                    -- Text column with moderate variety.         
    state               VARCHAR(80)     ENCODE BYTEDICT,                -- Repeating state names are a good fit for dictionary encoding.
    customer_tier       VARCHAR(20)     ENCODE BYTEDICT,                -- Low-cardinality values such as GOLD/SILVER/BRONZE.
    created_at          TIMESTAMP       ENCODE AZ64         NOT NULL,   -- Timestamp column.
    PRIMARY KEY(customer_id) 
)
DISTSTYLE ALL SORTKEY(customer_id);

-- Another small dimension table: DISTSTYLE ALL
CREATE TABLE IF NOT EXISTS sales.products (
    product_id          INTERER         ENCODE AZ64         NOT NULL,   -- Numeric identifier column.
    product_name        VARCHAR(120)    ENCODE ZSTD         NOT NULL,   -- Product names are descriptive text.
    category            varchar(60)     ENCODE BYTEDICT     NOT NULL,   -- Repeating categories are good for BYTEDICT.
    unit_price          NUMERIC(10,2)   ENCODE AZ64         NOT NULL,   -- Numeric measure column.
    is_active           BOOLEAN         ENCODE RAW          DEFAULT true,  -- Simple boolean column; RAW keeps it straightforward.
    PRIMARY KEY (product_id)
)
DISTSTYLE ALL SORTKEY(category, product_id);

-- Large transactional header table: DISTSTYLE KEY
-- We distribute by order_id because order_items will also use order_id.
CREATE TABLE IF NOT EXISTS sales.orders (
    order_id            INTEGER         ENCODE AZ64         NOT NULL,   -- Join key and transactional identifier.
    order_date          DATE            ENCODE AZ64         NOT NULL,   -- Frequently filtered date column.
    order_ts            TIMESTAMP       ENCODE AZ64         NOT NULL,   -- Event timestamp.
    customer_id         INTEGER         ENCODE AZ64         NOT NULL,   -- Foreign key style column.
    order_status        VARCHAR(10)     ENCODE BYTEDICT     NOT NULL,   -- Few repeating statuses such as COMPLETED/PENDING.
    payment_mode        VARCHAR(10)     ENCODE BYTEDICT     NOT NULL,   -- Few repeating payment method values.
    order_amount        NUMERIC(12, 2)  ENCODE AZ64         NOT NULL,   -- Numeric fact column.
    updated_at          TIMESTAMP       ENCODE AZ64         NOT NULL,   -- Audit/update timestamp.
    PRIMARY KEY (order_id)
)
DISTSTYLE KEY distkey (order_id) COMPOUND SORTKEY (order_date, order_id);

-- Large transactional detail table: DISTSTYLE KEY
-- Matching distkey with orders helps reduce data movement during joins.
CREATE TABLE IF NOT EXISTS sales.order_items (
    order_item_id       INTEGER         ENCODE AZ64         NOT NULL,   -- Detail row identifier.
    order_id            INTEGER         ENCODE AZ64         NOT NULL,   -- Shared join/distribution key.
    product_id          INTEGER         ENCODE AZ64         NOT NULL,   -- Product reference.
    quantity            INTEGER         ENCODE AZ64         NOT NULL,   -- Small numeric measure.
    unit_price          NUMERIC(10, 2)  ENCODE AZ64         NOT NULL,   -- Numeric measure.
    discount            NUMERIC(10, 2)  ENCODE AZ64         NOT NULL,   -- Numeric measure with repeated 0 values.
    line_amount         NUMERIC(10, 2)  ENCODE AZ64         NOT NULL,   -- Final line value.
    PRIMARY KEY (order_item_id)
)
DISTSTYLE KEY DISTKEY (order_id) COMPOUND SORTKEY (order_id, product_id);

-- Raw landing table: DISTSTYLE EVEN
-- A common staging pattern when join locality is not yet important.
CREATE TABLE IF NOT EXISTS staging.orders_delta (
    order_id            INTEGER         ENCODE AZ64         NOT NULL,   -- Numeric identifier.
    order_date          DATE            ENCODE AZ64         NOT NULL,   -- Incremental filtering column.
    order_ts            TIMESTAMP       ENCODE AZ64         NOT NULL,   -- Event timestamp.
    customer_id         INTEGER         ENCODE AZ64         NOT NULL,   -- Customer reference.
    order_status        VARCHAR(10)     ENCODE BYTEDICT     NOT NULL,   -- Repeating status values.
    payment_mode        VARCHAR(10)     ENCODE BYTEDICT     NOT NULL,   -- Repeating payment method values.
    order_amount        NUMERIC(12, 2)  ENCODE AZ64         NOT NULL,   -- Numeric fact column.
    updated_at          TIMESTAMP       ENCODE AZ64         NOT NULL,    -- Watermark/update timestamp.
)
DISTSTYLE EVEN SORTKEY(order_date, order_id);

-- Example sandbox table using DISTSTYLE AUTO
-- Good to explain Redshift's optimizer-managed distribution choice.
create table if not exists sandbox.daily_sales_snapshot (
    snapshot_date    date           encode az64      not null,  -- Snapshot grain date.
    category         varchar(60)    encode bytedict  not null,  -- Repeating reporting category.
    total_orders     integer        encode az64      not null,  -- Aggregated count.
    total_sales      numeric(12,2)  encode az64      not null   -- Aggregated sales amount.
)
diststyle auto
sortkey (snapshot_date, category);

-- Validation query:
-- svv_table_info is one of the most useful Redshift admin views.
-- It helps verify whether diststyle, sort keys, and encoding
-- decisions were applied as expected after table creation.
select
    schemaname,
    "table",
    diststyle,
    sortkey1,
    encoded
from svv_table_info
where schemaname in ('sales', 'staging', 'sandbox')
order by schemaname, "table";