-- SELECT *
-- FROM p2p.purchase_orders
-- WHERE total_amount > 40000;

SELECT 
* 
FROM p2p.purchase_orders po 
INNER JOIN p2p.suppliers s 
ON po.supplier_id = s.supplier_id
WHERE po.total_amount > 60000 and s.supplier_id = 1;


SELECT
*
FROM p2p.purchase_orders
WHERE total_amount < 60000;

SELECT supplier_id, avg(total_amount) as avg_total_amount
FROM p2p.purchase_orders
GROUP BY supplier_id;

SELECT supplier_id
FROM p2p.purchase_orders
GROUP BY supplier_id
HAVING COUNT(po_id) > 1;

CTE is stands for COMMON TABLE EXPRESSION which holds intermadiate query results into table name and we can further use it into multiple query in same sql statement. It is usefull for readibility, modularity, consistency for complex nexted queries. 

We use WITH table_name as () to define CTE

No, we can not access a CTE in a separate SQL statement after the original statement finishes. a CTE is not always faster than a subquery. Instead of writing complex nexted subquery, we can use cte for bettwer readibility, modularity of code.

we aggregate seven purchase order lines into three records before joining with three header records because if we join them without aggregate purchase order, it will create data redundancy in which financial data of purchase order headed can repeat for matching key.
