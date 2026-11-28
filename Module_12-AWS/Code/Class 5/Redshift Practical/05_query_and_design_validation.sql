-- ============================================================
-- 05. QUERYING AND DESIGN VALIDATION
-- Use this script to explain:
-- 1. How the loaded data looks
-- 2. Why tables were modeled with specific diststyles
-- 3. How sort keys help range-based filtering
-- Core logic:
-- The goal is not only to query data, but to connect table design
-- decisions with query behavior and performance.
-- ============================================================

-- Business query:
-- This joins fact and dimension tables to produce a sales view
-- by day, customer segment, and product category.
select
    o.order_date,
    c.customer_tier,
    p.category,
    sum(oi.quantity) as total_qty,
    sum(oi.line_amount) as total_sales
from sales.orders o
join sales.order_items oi
  on o.order_id = oi.order_id
join sales.customers c
  on o.customer_id = c.customer_id
join sales.products p
  on oi.product_id = p.product_id
group by 1, 2, 3
order by 1, 2, 3;

-- Explain plan:
-- EXPLAIN is useful for showing whether Redshift can join efficiently
-- or whether it must redistribute rows between nodes.
-- This is where distkey and diststyle design becomes visible.

explain
select
    o.order_date,
    p.category,
    sum(oi.line_amount) as total_sales
from sales.orders o
join sales.order_items oi
  on o.order_id = oi.order_id
join sales.products p
  on oi.product_id = p.product_id
where o.order_date between '2026-03-01' and '2026-03-05'
group by 1, 2;

-- Reporting query:
-- This is a realistic aggregation pattern for BI dashboards and helps show
-- how Redshift is used for fast summarized analytics.
select
    p.category,
    count(distinct o.order_id) as total_orders,
    sum(oi.line_amount) as total_sales,
    avg(oi.line_amount) as avg_line_amount
from sales.orders o
join sales.order_items oi
  on o.order_id = oi.order_id
join sales.products p
  on oi.product_id = p.product_id
group by 1
order by total_sales desc;