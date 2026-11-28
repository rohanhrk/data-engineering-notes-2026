-- ============================================================
-- 06. UNLOAD TO S3 AS A SINGLE FILE
-- This is useful when you want one easy-to-consume output file.
-- PARALLEL OFF forces Redshift to create a single file.
-- Core logic:
-- UNLOAD moves query results from Redshift back to S3.
-- This is very common when sharing curated outputs with downstream systems.
-- ============================================================

-- Replace placeholders before execution:
-- <YOUR_IAM_ROLE_ARN>
-- <YOUR_BUCKET>

-- Export a daily category sales report to S3.
-- The query inside UNLOAD can be any valid SELECT statement.
-- Because PARALLEL OFF is used, Redshift writes a single output file
-- instead of splitting data into multiple parts.

unload ('
    select
        o.order_date,
        p.category,
        sum(oi.line_amount) as total_sales
    from sales.orders o
    join sales.order_items oi
      on o.order_id = oi.order_id
    join sales.products p
      on oi.product_id = p.product_id
    group by 1, 2
    order by 1, 2
')
TO 's3://gds-learning-november/redshift-learning/unload/single_file/daily_category_sales_'
IAM_ROLE 'arn:aws:iam::502244072893:role/AWS-Redshift-access-role'
csv
header
allowoverwrite
PARALLEL OFF
