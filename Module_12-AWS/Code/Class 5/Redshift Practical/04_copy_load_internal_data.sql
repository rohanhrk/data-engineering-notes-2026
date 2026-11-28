-- ============================================================
-- 04. COPY DATA INTO INTERNAL TABLES
-- This script demonstrates bulk loading from S3 using COPY.
-- Upload the local files under data/internal/ to your S3 bucket first.
-- Core logic:
-- COPY is the standard high-performance way to load data into Redshift.
-- We load dimensions first, then fact tables, and finally the delta table
-- used later for incremental merge examples.
-- ============================================================

-- Replace placeholders before execution:
-- <YOUR_IAM_ROLE_ARN>
-- <YOUR_BUCKET>
-- <YOUR_REGION>

-- Reset the target tables before loading.
-- TRUNCATE keeps table definitions in place and removes old rows quickly.
truncate table sales.customers;
truncate table sales.products;
truncate table sales.orders;
truncate table sales.order_items;
truncate table staging.orders_delta;

-- Load customer dimension data from S3 into the internal Redshift table.
-- COPY options explained:
-- csv           : input file is comma-separated
-- ignoreheader  : skip the first row containing column names
-- dateformat    : parse dates automatically
-- timeformat    : parse timestamps automatically
-- blankasnull   : blank values become NULL
-- emptyasnull   : empty strings become NULL
-- trimblanks    : remove leading and trailing spaces
COPY sales.customers
FROM 's3://gds-learning-november/redshift-learning/internal/customers.csv'
IAM_ROLE 'arn:aws:iam::502244072893:role/AWS-Redshift-access-role'
REGION 'us-east-1'
csv
ignoreheader 1
dateformat 'auto'
timeformat 'auto'
emptyasnull
trimblanks;

-- Load product dimension data.
COPY sales.products
FROM 's3://gds-learning-november/redshift-learning/internal/products.csv'
IAM_ROLE 'arn:aws:iam::502244072893:role/AWS-Redshift-access-role'
REGION 'us-east-1'
csv
ignoreheader 1
dateformat 'auto'
timeformat 'auto'
emptyasnull
trimblanks;

-- Load order header fact data.
COPY sales.orders
FROM 's3://gds-learning-november/redshift-learning/internal/orders.csv'
IAM_ROLE 'arn:aws:iam::502244072893:role/AWS-Redshift-access-role'
REGION 'us-east-1'
csv
ignoreheader 1
dateformat 'auto'
timeformat 'auto'
emptyasnull
trimblanks;

-- Load order line-level detail data.
-- This table is intentionally distributed on order_id so it aligns with sales.orders.
COPY sales.order_items
FROM 's3://gds-learning-november/redshift-learning/internal/order_items.csv'
IAM_ROLE 'arn:aws:iam::502244072893:role/AWS-Redshift-access-role'
REGION 'us-east-1'
csv
ignoreheader 1
dateformat 'auto'
timeformat 'auto'
emptyasnull
trimblanks;

-- Load incremental change data into staging.
-- This is used later with MERGE to simulate a common delta load pattern.
COPY staging.orders_delta
FROM 's3://gds-learning-november/redshift-learning/internal/orders_delta.csv'
IAM_ROLE 'arn:aws:iam::502244072893:role/AWS-Redshift-access-role'
REGION 'us-east-1'
csv
ignoreheader 1
dateformat 'auto'
timeformat 'auto'
emptyasnull
trimblanks;

-- Validation query:
-- Use one combined result set to quickly confirm that every COPY command
-- loaded the expected number of records.
select 'sales.customers' as table_name, count(*) as row_count from sales.customers
union all
select 'sales.products' as table_name, count(*) as row_count from sales.products
union all
select 'sales.orders' as table_name, count(*) as row_count from sales.orders
union all
select 'sales.order_items' as table_name, count(*) as row_count from sales.order_items
union all
select 'staging.orders_delta' as table_name, count(*) as row_count from staging.orders_delta
order by 1;

-- Troubleshooting query:
-- stl_load_errors is the first place to check when a COPY command fails.
-- It tells you which file, column, and row caused the issue.
select query, filename, line_number, colname, err_reason
from stl_load_errors
order by starttime desc
limit 20;