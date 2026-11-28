-- ============================================================
-- 07. MULTIPART UNLOAD AND MANIFEST-BASED RELOAD
-- This script covers:
-- 1. Parallel unload producing multiple files
-- 2. Manifest file generation
-- 3. Reload from manifest into another internal table
-- Core logic:
-- This is a common enterprise pattern when output volume is larger
-- and we want both parallelism and a reliable manifest-driven reload.
-- ============================================================

-- Replace placeholders before execution:
-- <YOUR_IAM_ROLE_ARN>
-- <YOUR_BUCKET>
-- <YOUR_REGION>

-- Create a target table for reload testing.
-- We first create the receiving table so the manifest-based COPY has
-- a destination to load into after the UNLOAD finishes.

create table sandbox.daily_customer_sales_reload (
    order_date      date,
    customer_id     integer,
    total_orders    bigint,
    total_sales     numeric(38,2)
)
diststyle auto
sortkey (order_date, customer_id)
encode auto;

-- Multipart unload with manifest.
-- PARALLEL ON is the default, but kept explicitly for clarity.
-- MANIFEST VERBOSE tells Redshift to create a manifest file containing
-- the list of all generated part files and their metadata.

unload('
    select
        o.order_date,
        o.customer_id,
        count(distinct o.order_id) as total_orders,
        sum(oi.line_amount) as total_sales
    from sales.orders o
    join sales.order_items oi
      on o.order_id = oi.order_id
    group by 1, 2
    order by 1, 2
')
to 's3://gds-learning-november/redshift-learning/unload/multipart/daily_customer_sales_'
IAM_ROLE 'arn:aws:iam::502244072893:role/AWS-Redshift-access-role'
PARQUET
MANIFEST VERBOSE
allowoverwrite
PARALLEL ON;

-- After the above command runs, Redshift creates data files plus a manifest file.
-- The manifest name is based on the prefix above and generally ends with:
-- daily_customer_sales_manifest
--
-- Use that generated manifest file for reload.
-- With MANIFEST, COPY reads the explicit file list from the manifest
-- rather than scanning the S3 prefix loosely.
COPY sandbox.daily_customer_sales_reload
FROM 'https://gds-learning-november.s3.us-east-1.amazonaws.com/redshift-learning/unload/multipart/daily_customer_sales_manifest'
IAM_ROLE 'arn:aws:iam::502244072893:role/AWS-Redshift-access-role'
manifest
format as PARQUET;

-- Validation query:
-- Reloaded results should match the data that was unloaded.
select *
from sandbox.daily_customer_sales_reload
order by order_date, customer_id;