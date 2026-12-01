
-- Check 1: Validate record count

SELECT COUNT(*) AS total_departments
FROM p2p.departments;


-- Check 2: Identify duplicate business keys

SELECT
    department_code,
    COUNT(*) AS duplicate_count
FROM p2p.departments
GROUP BY department_code
HAVING COUNT(*) > 1;


-- Check 3: Identify missing or blank department names

SELECT *
FROM p2p.departments
WHERE department_name IS NULL
    OR TRIM(department_name) = '';
