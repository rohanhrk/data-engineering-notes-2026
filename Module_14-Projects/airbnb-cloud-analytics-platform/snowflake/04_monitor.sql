-- ==================================================
-- 04_monitoring.sql
-- AIRBNB CLOUD ANALYTICS PLATFORM
-- Data Quality and Operational Observability
-- ==================================================

-- ==================================================
-- 1. EXECUTION CONTEXT
-- ==================================================
USE ROLE SYSADMIN;
USE WAREHOUSE AIRBNB_DEV_WH;
USE DATABASE AIRBNB_DEV_DB;
CREATE SCHEMA IF NOT EXISTS MONITORING;
USE SCHEMA MONITORING;

-- ==================================================
-- 2. DATA QUALITY RESULTS TABLE
-- Grain: One test result per dbt invocation
-- Populated by scripts/load_dq_results.py
-- ==================================================
CREATE TABLE IF NOT EXISTS DQ_TEST_RESULTS (
    RUN_ID           VARCHAR NOT NULL,
    TEST_ID          VARCHAR NOT NULL,
    TEST_NAME        VARCHAR,
    MODEL_NAME       VARCHAR,
    DATA_LAYER       VARCHAR,
    TEST_TYPE        VARCHAR,
    STATUS           VARCHAR,
    FAILURE_COUNT    NUMBER,
    EXECUTION_TIME   FLOAT,
    ERROR_MESSAGE    VARCHAR,
    EXECUTED_AT      TIMESTAMP_NTZ,
    INGESTED_AT      TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP(),
    CONSTRAINT PK_DQ_TEST_RESULTS PRIMARY KEY (RUN_ID, TEST_ID)
);

-- ==================================================
-- 3. NORMALIZED TEST RESULTS
-- Centralized status and metadata normalization
-- ==================================================
CREATE OR REPLACE VIEW DQ_NORMALIZED_RESULTS
COPY GRANTS
AS
SELECT
    RUN_ID,
    TEST_ID,
    COALESCE(TEST_NAME, TEST_ID) AS TEST_NAME,
    COALESCE(MODEL_NAME, 'UNKNOWN') AS MODEL_NAME,
    COALESCE(
        UPPER(TRIM(DATA_LAYER)),
        'UNKNOWN'
    ) AS DATA_LAYER,
    COALESCE(TEST_TYPE, 'UNKNOWN') AS TEST_TYPE,
    CASE
        WHEN LOWER(TRIM(STATUS)) IN (
            'pass',
            'fail',
            'warn',
            'error',
            'skipped'
        )
        THEN LOWER(TRIM(STATUS))
        ELSE 'unknown'
    END AS STATUS,
    FAILURE_COUNT,
    EXECUTION_TIME,
    ERROR_MESSAGE,
    EXECUTED_AT,
    INGESTED_AT
FROM DQ_TEST_RESULTS;

-- ==================================================
-- 4. DATA QUALITY RUN SUMMARY
-- Grain: One record per dbt invocation
-- ==================================================
CREATE OR REPLACE VIEW DQ_RUN_SUMMARY
COPY GRANTS
AS
WITH aggregated AS (
    SELECT
        RUN_ID,
        MAX(EXECUTED_AT) AS EXECUTED_AT,
        COUNT(*) AS TOTAL_TESTS,
        SUM(IFF(STATUS = 'pass', 1, 0)) AS PASSED_TESTS,
        SUM(IFF(STATUS = 'fail', 1, 0)) AS FAILED_TESTS,
        SUM(IFF(STATUS = 'warn', 1, 0)) AS WARNING_TESTS,
        SUM(IFF(STATUS = 'error', 1, 0)) AS ERROR_TESTS,
        SUM(IFF(STATUS = 'skipped', 1, 0)) AS SKIPPED_TESTS,
        SUM(IFF(STATUS = 'unknown', 1, 0)) AS UNKNOWN_TESTS,
        ROUND(
            SUM(EXECUTION_TIME),
            2
        ) AS TOTAL_TEST_EXECUTION_SECONDS
    FROM DQ_NORMALIZED_RESULTS
    GROUP BY RUN_ID
)
SELECT
    *,
    PASSED_TESTS + FAILED_TESTS + WARNING_TESTS AS EVALUATED_TESTS,
    ROUND(
        100.0 * PASSED_TESTS
        / NULLIF(
            PASSED_TESTS + FAILED_TESTS + WARNING_TESTS,
            0
        ),
        2
    ) AS DQ_SCORE,
    ROUND(
        100.0 * (
            PASSED_TESTS + FAILED_TESTS + WARNING_TESTS
        ) / NULLIF(TOTAL_TESTS, 0),
        2
    ) AS EXECUTION_COVERAGE,
    CASE
        WHEN ERROR_TESTS > 0 THEN 'ERROR'
        WHEN FAILED_TESTS > 0 THEN 'FAILED'
        WHEN SKIPPED_TESTS > 0 OR UNKNOWN_TESTS > 0 THEN 'INCOMPLETE'
        WHEN WARNING_TESTS > 0 THEN 'WARNING'
        WHEN PASSED_TESTS = TOTAL_TESTS THEN 'PASSED'
        ELSE 'UNKNOWN'
    END AS RUN_STATUS
FROM aggregated;

-- ==================================================
-- 5. DATA QUALITY LAYER SUMMARY
-- Grain: One record per invocation per data layer
-- ==================================================
CREATE OR REPLACE VIEW DQ_LAYER_SUMMARY
COPY GRANTS
AS
WITH aggregated AS (
    SELECT
        RUN_ID,
        DATA_LAYER,
        MAX(EXECUTED_AT) AS EXECUTED_AT,
        COUNT(*) AS TOTAL_TESTS,
        SUM(IFF(STATUS = 'pass', 1, 0)) AS PASSED_TESTS,
        SUM(IFF(STATUS = 'fail', 1, 0)) AS FAILED_TESTS,
        SUM(IFF(STATUS = 'warn', 1, 0)) AS WARNING_TESTS,
        SUM(IFF(STATUS = 'error', 1, 0)) AS ERROR_TESTS,
        SUM(IFF(STATUS = 'skipped', 1, 0)) AS SKIPPED_TESTS,
        SUM(IFF(STATUS = 'unknown', 1, 0)) AS UNKNOWN_TESTS
    FROM DQ_NORMALIZED_RESULTS
    GROUP BY
        RUN_ID,
        DATA_LAYER
)
SELECT
    *,
    ROUND(
        100.0 * PASSED_TESTS /
        NULLIF(
            PASSED_TESTS + FAILED_TESTS + WARNING_TESTS,
            0
        ),
        2
    ) AS DQ_SCORE,
    ROUND(
        100.0 * (
            PASSED_TESTS
            + FAILED_TESTS
            + WARNING_TESTS
        )
        / NULLIF(TOTAL_TESTS, 0),
        2
    ) AS EXECUTION_COVERAGE,
    CASE
        WHEN ERROR_TESTS > 0 THEN 'ERROR'
        WHEN FAILED_TESTS > 0 THEN 'FAILED'
        WHEN SKIPPED_TESTS > 0 OR UNKNOWN_TESTS > 0 THEN 'INCOMPLETE'
        WHEN WARNING_TESTS > 0 THEN 'WARNING'
        WHEN PASSED_TESTS = TOTAL_TESTS THEN 'PASSED'
        ELSE 'UNKNOWN'
    END AS LAYER_STATUS
FROM aggregated;

-- ==================================================
-- 6. LATEST DATA QUALITY RUN
-- Grain: One record
-- ==================================================
CREATE OR REPLACE VIEW DQ_LATEST_RUN
COPY GRANTS
AS
SELECT *
FROM DQ_RUN_SUMMARY
QUALIFY ROW_NUMBER() OVER (
    ORDER BY
        EXECUTED_AT DESC NULLS LAST,
        RUN_ID DESC
) = 1;

-- ==================================================
-- 7. LATEST DATA QUALITY RESULTS BY LAYER
-- ==================================================
CREATE OR REPLACE VIEW DQ_LATEST_LAYER_SUMMARY
COPY GRANTS
AS
SELECT layer_summary.*
FROM DQ_LAYER_SUMMARY layer_summary
INNER JOIN DQ_LATEST_RUN latest_run
    ON layer_summary.RUN_ID = latest_run.RUN_ID;

-- ==================================================
-- 8. LATEST NON-PASSING TESTS
-- Includes warnings, failures and execution errors
-- ==================================================
CREATE OR REPLACE VIEW DQ_LATEST_FAILURES
COPY GRANTS
AS
SELECT
    results.*
FROM DQ_NORMALIZED_RESULTS results
INNER JOIN DQ_LATEST_RUN latest_run
    ON results.RUN_ID = latest_run.RUN_ID
WHERE results.STATUS <> 'pass';

-- ==================================================
-- 9. HISTORICAL DATA QUALITY TREND
-- Compare quality scores between invocations
-- ==================================================
CREATE OR REPLACE VIEW DQ_QUALITY_TREND
COPY GRANTS
AS
WITH history AS (
    SELECT
        RUN_ID,
        EXECUTED_AT,
        TOTAL_TESTS,
        PASSED_TESTS,
        FAILED_TESTS,
        WARNING_TESTS,
        ERROR_TESTS,
        SKIPPED_TESTS,
        DQ_SCORE,
        EXECUTION_COVERAGE,
        RUN_STATUS,
        LAG(DQ_SCORE) OVER (
            ORDER BY
                EXECUTED_AT NULLS FIRST,
                RUN_ID
        ) AS PREVIOUS_DQ_SCORE
    FROM DQ_RUN_SUMMARY
)
SELECT
    *,
    ROUND(
        DQ_SCORE - PREVIOUS_DQ_SCORE,
        2
    ) AS DQ_SCORE_CHANGE
FROM history;

-- ==================================================
-- 10. HISTORICAL TEST PERFORMANCE
-- Grain: One record per test definition
-- ==================================================
CREATE OR REPLACE VIEW DQ_TEST_HISTORY
COPY GRANTS
AS
SELECT
    TEST_ID,
    TEST_NAME,
    MODEL_NAME,
    DATA_LAYER,
    TEST_TYPE,
    COUNT(*) AS TOTAL_EXECUTIONS,
    SUM(IFF(STATUS = 'pass', 1, 0))
        AS PASSED_EXECUTIONS,
    SUM(IFF(STATUS = 'fail', 1, 0))
        AS FAILED_EXECUTIONS,
    SUM(IFF(STATUS = 'warn', 1, 0))
        AS WARNING_EXECUTIONS,
    SUM(IFF(STATUS = 'error', 1, 0))
        AS ERROR_EXECUTIONS,
    SUM(IFF(STATUS = 'skipped', 1, 0))
        AS SKIPPED_EXECUTIONS,
    SUM(IFF(STATUS = 'unknown', 1, 0))
        AS UNKNOWN_EXECUTIONS,
    ROUND(
        100.0 * SUM(IFF(STATUS = 'pass', 1, 0))
        / NULLIF(
            SUM(
                IFF(
                    STATUS IN ('pass', 'fail', 'warn'),
                    1,
                    0
                )
            ),
            0
        ),
        2
    ) AS TEST_PASS_RATE,
    ROUND(
        AVG(EXECUTION_TIME),
        2
    ) AS AVG_EXECUTION_SECONDS,
    ROUND(
        MAX(EXECUTION_TIME),
        2
    ) AS MAX_EXECUTION_SECONDS,
    MIN(EXECUTED_AT) AS FIRST_EXECUTED_AT,
    MAX(EXECUTED_AT) AS LAST_EXECUTED_AT,
    MAX(
        IFF(
            STATUS IN ('fail', 'warn'),
            EXECUTED_AT,
            NULL
        )
    ) AS LAST_VIOLATION_AT
FROM DQ_NORMALIZED_RESULTS
GROUP BY
    TEST_ID,
    TEST_NAME,
    MODEL_NAME,
    DATA_LAYER,
    TEST_TYPE;

-- ==================================================
-- 11. INGESTION ERROR SUMMARY
-- Depends on 01_ddl.sql ingestion errors table
-- ==================================================
CREATE OR REPLACE VIEW DQ_INGESTION_ERROR_SUMMARY
COPY GRANTS
AS
SELECT
    SOURCE_TABLE,
    ERROR_CATEGORY,
    ERROR_CODE,
    COUNT(*) AS ERROR_COUNT,
    COUNT(DISTINCT SOURCE_FILE_NAME)
        AS AFFECTED_FILES,
    COUNT(DISTINCT LOAD_QUERY_ID)
        AS AFFECTED_LOADS,
    MIN(QUARANTINED_AT)
        AS FIRST_DETECTED_AT,
    MAX(QUARANTINED_AT)
        AS LAST_DETECTED_AT
FROM AIRBNB_DEV_DB.QUARANTINE.INGESTION_ERRORS
GROUP BY
    SOURCE_TABLE,
    ERROR_CATEGORY,
    ERROR_CODE;

-- ==================================================
-- 12. DAILY INGESTION ERROR TREND
-- ==================================================
CREATE OR REPLACE VIEW DQ_INGESTION_ERROR_TREND
COPY GRANTS
AS
SELECT
    TO_DATE(
        CONVERT_TIMEZONE('UTC', QUARANTINED_AT)
    ) AS ERROR_DATE,
    SOURCE_TABLE,
    COUNT(*) AS ERROR_COUNT,
    COUNT(DISTINCT SOURCE_FILE_NAME)
        AS AFFECTED_FILES,
    COUNT(DISTINCT LOAD_QUERY_ID)
        AS AFFECTED_LOADS
FROM AIRBNB_DEV_DB.QUARANTINE.INGESTION_ERRORS
GROUP BY
    1, 2;

-- ==================================================
-- 13. VALIDATE MONITORING OBJECTS
-- ==================================================
SHOW TABLES IN SCHEMA MONITORING;

SHOW VIEWS IN SCHEMA MONITORING;

-- ==================================================
-- 14. VALIDATE MONITORING TABLE GRAIN
-- Expected: Zero rows
-- ==================================================
SELECT
    RUN_ID,
    TEST_ID,
    COUNT(*) AS DUPLICATE_COUNT
FROM DQ_TEST_RESULTS
GROUP BY
    RUN_ID,
    TEST_ID
HAVING COUNT(*) > 1;

-- ==================================================
-- 15. VALIDATE TEST STATUS RECONCILIATION
-- Expected: Zero rows
-- ==================================================
SELECT *
FROM DQ_RUN_SUMMARY
WHERE TOTAL_TESTS <> (
    PASSED_TESTS
    + FAILED_TESTS
    + WARNING_TESTS
    + ERROR_TESTS
    + SKIPPED_TESTS
    + UNKNOWN_TESTS
);

-- ==================================================
-- 16. MONITORING PREVIEW
-- ==================================================
SELECT *
FROM DQ_LATEST_RUN;

SELECT *
FROM DQ_LATEST_LAYER_SUMMARY
ORDER BY DATA_LAYER;

SELECT *
FROM DQ_LATEST_FAILURES
ORDER BY DATA_LAYER, TEST_NAME;

SELECT *
FROM DQ_QUALITY_TREND
ORDER BY EXECUTED_AT DESC;

SELECT *
FROM DQ_INGESTION_ERROR_SUMMARY
ORDER BY ERROR_COUNT DESC;

-- ==================================================
-- END OF MONITORING CONFIGURATION
-- ==================================================