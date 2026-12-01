-- Check 1: Calculate the total purchase order header value
SELECT
    SUM(total_amount) AS header_total
FROM p2p.purchase_order_headers;

-- Check 2: Inspect header-to-line JOIN behaviour
SELECT
    ph.po_id,
    ph.total_amount AS header_amount,
    pl.line_number,
    pl.item_name,
    pl.quantity * pl.unit_price AS line_amount
FROM p2p.purchase_order_headers ph
INNER JOIN p2p.purchase_order_lines pl
    ON ph.po_id = pl.po_id
ORDER BY ph.po_id, pl.line_number;

-- Check 3: Demonstrate incorrect financial aggregation
SELECT
    SUM(ph.total_amount) AS incorrect_total
FROM p2p.purchase_order_headers ph
INNER JOIN p2p.purchase_order_lines pl
    ON ph.po_id = pl.po_id;

-- Aggregate line records to purchase order level
SELECT
    po_id,
    SUM(quantity * unit_price) AS line_total
FROM p2p.purchase_order_lines
GROUP BY po_id;

-- Reconcile headers and lines using a derived table
SELECT
    ph.po_id,
    ph.total_amount AS header_amount,
    lt.line_total
FROM p2p.purchase_order_headers ph
LEFT JOIN (
    SELECT
        po_id,
        SUM(quantity * unit_price) AS line_total
    FROM p2p.purchase_order_lines
    GROUP BY po_id
) AS lt
    ON ph.po_id = lt.po_id
ORDER BY ph.po_id;

-- CTE practice: Aggregate line amounts by purchase order
WITH line_totals AS (
    SELECT
        po_id,
        SUM(quantity * unit_price) AS line_total
    FROM p2p.purchase_order_lines
    GROUP BY po_id
)
SELECT *
FROM line_totals;

-- CASE practice: Classify purchase orders by value
SELECT
    po_id,
    total_amount,
    CASE
        WHEN total_amount > 50000 THEN 'HIGH'
        ELSE 'STANDARD'
    END AS order_category
FROM p2p.purchase_order_headers
ORDER BY po_id;


-- Purchase order financial reconciliation

WITH line_totals AS (
    SELECT
        po_id,
        COUNT(*) AS line_count,
        SUM(quantity * unit_price) AS line_total
    FROM p2p.purchase_order_lines
    GROUP BY po_id
)
SELECT
    ph.po_id,
    ph.total_amount AS header_amount,
    COALESCE(lt.line_count, 0) AS line_count,
    COALESCE(lt.line_total, 0) AS calculated_line_total,
    ph.total_amount - COALESCE(lt.line_total, 0)
        AS amount_difference,
    CASE
        WHEN lt.po_id IS NULL THEN 'MISSING_LINES'
        WHEN ph.total_amount = lt.line_total THEN 'MATCHED'
        ELSE 'AMOUNT_MISMATCH'
    END AS reconciliation_status
FROM p2p.purchase_order_headers ph
LEFT JOIN line_totals lt
    ON ph.po_id = lt.po_id
ORDER BY ph.po_id;


-- Return purchase orders that failed reconciliation

WITH line_totals AS (
    SELECT
        po_id,
        COUNT(*) AS line_count,
        SUM(quantity * unit_price) AS line_total
    FROM p2p.purchase_order_lines
    GROUP BY po_id
),
reconciliation AS (
    SELECT
        ph.po_id,
        ph.total_amount AS header_amount,
        COALESCE(lt.line_count, 0) AS line_count,
        COALESCE(lt.line_total, 0) AS calculated_line_total,
        ph.total_amount - COALESCE(lt.line_total, 0)
            AS amount_difference,
        CASE
            WHEN lt.po_id IS NULL THEN 'MISSING_LINES'
            WHEN ph.total_amount = lt.line_total THEN 'MATCHED'
            ELSE 'AMOUNT_MISMATCH'
        END AS reconciliation_status
    FROM p2p.purchase_order_headers ph
    LEFT JOIN line_totals lt
        ON ph.po_id = lt.po_id
)
SELECT *
FROM reconciliation
WHERE reconciliation_status <> 'MATCHED'
ORDER BY po_id;

SELECT 
    i.item_code, i.item_name, COALESCE(SUM(pl.quantity * pl.unit_price), 0) AS total_order_value
FROM p2p.items i
LEFT JOIN p2p.purchase_order_lines pl
    ON i.item_id = pl.item_id
GROUP BY i.item_code, i.item_name



