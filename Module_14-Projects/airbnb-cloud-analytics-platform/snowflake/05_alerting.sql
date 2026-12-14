-- ==================================================
-- AIRBNB CLOUD ANALYTICS PLATFORM
-- FILE: 05_alerting.sql
-- PURPOSE: Automated DQ failure email notifications
-- ==================================================


-- ==================================================
-- 1. CREATE EMAIL NOTIFICATION INTEGRATION
-- ==================================================

USE ROLE ACCOUNTADMIN;

CREATE NOTIFICATION INTEGRATION IF NOT EXISTS AIRBNB_EMAIL_INT
    TYPE = EMAIL
    ENABLED = TRUE
    ALLOWED_RECIPIENTS = ('YOUR_VERIFIED_EMAIL')
    COMMENT = 'Email notification integration for Airbnb data quality alerts';

DESC NOTIFICATION INTEGRATION AIRBNB_EMAIL_INT;


-- ==================================================
-- 2. GRANT REQUIRED PERMISSIONS
-- ==================================================

GRANT USAGE
    ON INTEGRATION AIRBNB_EMAIL_INT
    TO ROLE SYSADMIN;

GRANT EXECUTE ALERT
    ON ACCOUNT
    TO ROLE SYSADMIN;

GRANT EXECUTE MANAGED ALERT
    ON ACCOUNT
    TO ROLE SYSADMIN;


-- ==================================================
-- 3. SET PROJECT EXECUTION CONTEXT
-- ==================================================

USE ROLE SYSADMIN;
USE WAREHOUSE AIRBNB_DEV_WH;
USE DATABASE AIRBNB_DEV_DB;
USE SCHEMA MONITORING;

SELECT
    CURRENT_ROLE() AS ROLE_NAME,
    CURRENT_WAREHOUSE() AS WAREHOUSE_NAME,
    CURRENT_DATABASE() AS DATABASE_NAME,
    CURRENT_SCHEMA() AS SCHEMA_NAME;


-- ==================================================
-- 4. VALIDATE EXISTING MONITORING TABLE
-- ==================================================

DESC TABLE AIRBNB_DEV_DB.MONITORING.DQ_TEST_RESULTS;

SELECT
    STATUS,
    COUNT(*) AS TEST_COUNT,
    SUM(COALESCE(FAILURE_COUNT, 0)) AS FAILURE_COUNT
FROM AIRBNB_DEV_DB.MONITORING.DQ_TEST_RESULTS
GROUP BY STATUS
ORDER BY STATUS;


-- ==================================================
-- 5. ENABLE CHANGE TRACKING
-- ==================================================

ALTER TABLE AIRBNB_DEV_DB.MONITORING.DQ_TEST_RESULTS
    SET CHANGE_TRACKING = TRUE;


-- ==================================================
-- 6. TEST EMAIL NOTIFICATION
-- Execute manually during initial setup
-- ==================================================

CALL SYSTEM$SEND_EMAIL(
    'AIRBNB_EMAIL_INT',
    'YOUR_VERIFIED_EMAIL',
    '[TEST] Airbnb Cloud Analytics Platform',
    'The email notification integration has been configured successfully.

Project: Airbnb Cloud Analytics Platform
Environment: DEV
Component: Data Quality Monitoring

This is a test notification from Snowflake.'
);


-- ==================================================
-- 7. CREATE DATA QUALITY FAILURE ALERT
-- Serverless alert triggered by newly inserted results
-- ==================================================

CREATE ALERT IF NOT EXISTS
    AIRBNB_DEV_DB.MONITORING.DQ_FAILURE_ALERT
    COMMENT = 'Send email notifications for newly recorded DQ failures'
    SUSPEND_ALERT_AFTER_NUM_FAILURES = 3
    IF (
        EXISTS (
            SELECT
                RUN_ID,
                TEST_ID,
                TEST_NAME,
                DATA_LAYER,
                STATUS,
                FAILURE_COUNT,
                EXECUTED_AT
            FROM AIRBNB_DEV_DB.MONITORING.DQ_TEST_RESULTS
            WHERE UPPER(TRIM(STATUS)) IN (
                'FAIL',
                'FAILED',
                'ERROR'
            )
        )
    )
    THEN
        BEGIN
            LET EMAIL_BODY VARCHAR;

            SELECT
                'AIRBNB CLOUD ANALYTICS PLATFORM'
                || '\n'
                || '================================'
                || '\n'
                || 'Environment: DEV'
                || '\n'
                || 'Severity: CRITICAL'
                || '\n'
                || 'Component: Data Quality Monitoring'
                || '\n\n'
                || 'New failed quality results: '
                || COUNT(*)::VARCHAR
                || '\n\n'
                || 'Affected checks:'
                || '\n'
                || COALESCE(
                    LISTAGG(
                        'Run: '
                        || COALESCE(RUN_ID::VARCHAR, 'UNKNOWN')
                        || ' | Test: '
                        || COALESCE(TEST_NAME, TEST_ID, 'UNKNOWN')
                        || ' | Layer: '
                        || COALESCE(DATA_LAYER, 'UNKNOWN')
                        || ' | Status: '
                        || COALESCE(STATUS, 'UNKNOWN')
                        || ' | Failures: '
                        || COALESCE(
                            FAILURE_COUNT::VARCHAR,
                            'UNKNOWN'
                        ),
                        '\n'
                    ) WITHIN GROUP (
                        ORDER BY EXECUTED_AT DESC, TEST_ID
                    ),
                    'No failure details available'
                )
                || '\n\n'
                || 'Recommended actions:'
                || '\n'
                || '1. Open the Snowsight Data Quality Dashboard.'
                || '\n'
                || '2. Review the Failure Investigation tile.'
                || '\n'
                || '3. Review rejected records and reconciliation.'
                || '\n'
                || '4. Identify and resolve the root cause.'
                || '\n'
                || '5. Rerun the affected pipeline.'
                || '\n\n'
                || 'This notification was generated automatically.'
            INTO :EMAIL_BODY
            FROM (
                SELECT *
                FROM TABLE(
                    RESULT_SCAN(
                        SNOWFLAKE.ALERT.GET_CONDITION_QUERY_UUID()
                    )
                )
                ORDER BY EXECUTED_AT DESC, TEST_ID
                LIMIT 20
            );

            CALL SYSTEM$SEND_EMAIL(
                'AIRBNB_EMAIL_INT',
                'YOUR_VERIFIED_EMAIL',
                '[CRITICAL] Airbnb Data Quality Failure',
                :EMAIL_BODY
            );
        END;


-- ==================================================
-- 8. VALIDATE ALERT CONFIGURATION
-- ==================================================

SHOW ALERTS LIKE 'DQ_FAILURE_ALERT'
    IN SCHEMA AIRBNB_DEV_DB.MONITORING;

DESC ALERT AIRBNB_DEV_DB.MONITORING.DQ_FAILURE_ALERT;


-- ==================================================
-- 9. ENABLE AUTOMATED ALERTING
-- Execute only after approving serverless compute costs
-- ==================================================

-- ALTER ALERT AIRBNB_DEV_DB.MONITORING.DQ_FAILURE_ALERT
--     RESUME;


-- ==================================================
-- 10. MONITOR ALERT EXECUTION HISTORY
-- ==================================================

SELECT
    DATABASE_NAME,
    SCHEMA_NAME,
    NAME AS ALERT_NAME,
    STATE,
    SCHEDULED_TIME,
    COMPLETED_TIME,
    ERROR_CODE,
    ERROR_MESSAGE
FROM TABLE(
    AIRBNB_DEV_DB.INFORMATION_SCHEMA.ALERT_HISTORY(
        RESULT_LIMIT => 100
    )
)
WHERE NAME = 'DQ_FAILURE_ALERT'
    AND DATABASE_NAME = 'AIRBNB_DEV_DB'
    AND SCHEMA_NAME = 'MONITORING'
ORDER BY SCHEDULED_TIME DESC;


-- ==================================================
-- 11. MONITOR EMAIL NOTIFICATION HISTORY
-- ==================================================

SELECT *
FROM TABLE(
    AIRBNB_DEV_DB.INFORMATION_SCHEMA.NOTIFICATION_HISTORY(
        RESULT_LIMIT => 100
    )
)
ORDER BY CREATED DESC;


-- ==================================================
-- 12. ALERT OPERATIONAL CONTROLS
-- Execute manually when required
-- ==================================================

-- Suspend alert during maintenance

-- ALTER ALERT AIRBNB_DEV_DB.MONITORING.DQ_FAILURE_ALERT
--     SUSPEND;

-- Resume alert after maintenance

-- ALTER ALERT AIRBNB_DEV_DB.MONITORING.DQ_FAILURE_ALERT
--     RESUME;