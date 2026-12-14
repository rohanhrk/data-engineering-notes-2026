-- ==================================================
-- 03_load.sql
-- AIRBNB CLOUD ANALYTICS PLATFORM
-- Fault-tolerant ingestion and error quarantine
-- ==================================================


ALTER TABLE HOSTS SET ERROR_LOGGING = TRUE;
ALTER TABLE LISTINGS SET ERROR_LOGGING = TRUE;
ALTER TABLE BOOKINGS SET ERROR_LOGGING = TRUE;

-- ==================================================
-- 1. EXECUTION CONTEXT
-- ==================================================
USE ROLE SYSADMIN;
USE WAREHOUSE AIRBNB_DEV_WH;
USE DATABASE AIRBNB_DEV_DB;
USE SCHEMA STAGING;

ALTER SESSION SET QUERY_TAG = 'AIRBNB_SOURCE_INGESTION';

-- ==================================================
-- 2. VALIDATE FILE AVAILABILITY
-- ==================================================
LIST @AIRBNB_S3_STAGE/hosts/;

LIST @AIRBNB_S3_STAGE/listings/;

LIST @AIRBNB_S3_STAGE/bookings/;

-- ==================================================
-- 3. LOAD HOSTS
-- ==================================================
COPY INTO HOSTS (
    HOST_ID,
    HOST_NAME,
    HOST_SINCE,
    IS_SUPERHOST,
    RESPONSE_RATE,
    CREATED_AT,
    INGESTED_AT
)
FROM (
    SELECT
        $1,
        $2,
        $3,
        $4,
        $5,
        $6,
        METADATA$START_SCAN_TIME
    FROM @AIRBNB_S3_STAGE/hosts/

)
FILE_FORMAT = (FORMAT_NAME = 'AIRBNB_CSV_FORMAT')
PATTERN = '.*[.]csv'
ON_ERROR = 'CONTINUE'
FORCE = FALSE
PURGE = FALSE;

-- Capture COPY query ID immediately
SET HOSTS_LOAD_ID = LAST_QUERY_ID();

-- ==================================================
-- 3.1 QUARANTINE HOSTS INGESTION ERRORS
-- ==================================================
INSERT INTO QUARANTINE.INGESTION_ERRORS (
    LOAD_QUERY_ID,
    SOURCE_TABLE,
    SOURCE_FILE_NAME,
    SOURCE_LINE_NUMBER,
    ERROR_CATEGORY,
    ERROR_CODE,
    ERROR_MESSAGE,
    REJECTED_RECORD
)
SELECT
    $HOSTS_LOAD_ID,
    'HOSTS',
    FILE,
    LINE,
    CATEGORY,
    CODE,
    ERROR,
    REJECTED_RECORD
FROM TABLE(
    VALIDATE(
        HOSTS,
        JOB_ID => $HOSTS_LOAD_ID
    )
);

-- ==================================================
-- 4. LOAD LISTINGS
-- ==================================================
COPY INTO LISTINGS (
    LISTING_ID,
    HOST_ID,
    PROPERTY_TYPE,
    ROOM_TYPE,
    CITY,
    COUNTRY,
    ACCOMMODATES,
    BEDROOMS,
    BATHROOMS,
    PRICE_PER_NIGHT,
    CREATED_AT,
    INGESTED_AT
)
FROM (
    SELECT
        $1,
        $2,
        $3,
        $4,
        $5,
        $6,
        $7,
        $8,
        $9,
        $10,
        $11,
        METADATA$START_SCAN_TIME
    FROM @AIRBNB_S3_STAGE/listings/
)
FILE_FORMAT = (FORMAT_NAME = 'AIRBNB_CSV_FORMAT')
PATTERN = '.*[.]csv'
ON_ERROR = 'CONTINUE'
FORCE = FALSE
PURGE = FALSE;

SET LISTINGS_LOAD_ID = LAST_QUERY_ID();

-- ==================================================
-- 4.1 QUARANTINE LISTINGS INGESTION ERRORS
-- ==================================================
INSERT INTO QUARANTINE.INGESTION_ERRORS (
    LOAD_QUERY_ID,
    SOURCE_TABLE,
    SOURCE_FILE_NAME,
    SOURCE_LINE_NUMBER,
    ERROR_CATEGORY,
    ERROR_CODE,
    ERROR_MESSAGE,
    REJECTED_RECORD
)
SELECT
    $LISTINGS_LOAD_ID,
    'LISTINGS',
    FILE,
    LINE,
    CATEGORY,
    CODE,
    ERROR,
    REJECTED_RECORD
FROM TABLE(
    VALIDATE(
        LISTINGS,
        JOB_ID => $LISTINGS_LOAD_ID
    )
);

-- ==================================================
-- 5. LOAD BOOKINGS
-- ==================================================
COPY INTO BOOKINGS (
    BOOKING_ID,
    LISTING_ID,
    BOOKING_DATE,
    NIGHTS_BOOKED,
    BOOKING_AMOUNT,
    CLEANING_FEE,
    SERVICE_FEE,
    BOOKING_STATUS,
    CREATED_AT,
    INGESTED_AT
)
FROM (
    SELECT
        $1,
        $2,
        $3,
        $4,
        $5,
        $6,
        $7,
        $8,
        $9,
        METADATA$START_SCAN_TIME
    FROM @AIRBNB_S3_STAGE/bookings/
)
FILE_FORMAT = (FORMAT_NAME = 'AIRBNB_CSV_FORMAT')
PATTERN = '.*[.]csv'
ON_ERROR = 'CONTINUE'
FORCE = FALSE
PURGE = FALSE;

SET BOOKINGS_LOAD_ID = LAST_QUERY_ID();

-- ==================================================
-- 5.1 QUARANTINE BOOKINGS INGESTION ERRORS
-- ==================================================
INSERT INTO QUARANTINE.INGESTION_ERRORS (
    LOAD_QUERY_ID,
    SOURCE_TABLE,
    SOURCE_FILE_NAME,
    SOURCE_LINE_NUMBER,
    ERROR_CATEGORY,
    ERROR_CODE,
    ERROR_MESSAGE,
    REJECTED_RECORD
)
SELECT
    $BOOKINGS_LOAD_ID,
    'BOOKINGS',
    FILE,
    LINE,
    CATEGORY,
    CODE,
    ERROR,
    REJECTED_RECORD
FROM TABLE(
    VALIDATE(
        BOOKINGS,
        JOB_ID => $BOOKINGS_LOAD_ID
    )
);

-- ==================================================
-- 6. STAGING ROW COUNTS
-- ==================================================
SELECT
    'HOSTS' AS TABLE_NAME,
    COUNT(*) AS RECORD_COUNT
FROM HOSTS
UNION ALL
SELECT
    'LISTINGS',
    COUNT(*)
FROM LISTINGS
UNION ALL
SELECT
    'BOOKINGS',
    COUNT(*)
FROM BOOKINGS
ORDER BY TABLE_NAME;

-- ==================================================
-- 7. CURRENT LOAD ERROR SUMMARY
-- ==================================================
SELECT
    SOURCE_TABLE,
    COUNT(*) AS TOTAL_ERRORS,
    COUNT(DISTINCT SOURCE_FILE_NAME)
        AS AFFECTED_FILES
FROM QUARANTINE.INGESTION_ERRORS
WHERE LOAD_QUERY_ID IN (
    $HOSTS_LOAD_ID,
    $LISTINGS_LOAD_ID,
    $BOOKINGS_LOAD_ID
)
GROUP BY SOURCE_TABLE
ORDER BY SOURCE_TABLE;

-- ==================================================
-- 8. FINANCIAL BASELINE
-- Raw staging metrics for diagnostics only
-- ==================================================
SELECT
    LOWER(TRIM(BOOKING_STATUS))
        AS BOOKING_STATUS,
    COUNT(*) AS TOTAL_BOOKINGS,
    SUM(NIGHTS_BOOKED) AS TOTAL_NIGHTS,
    SUM(
        BOOKING_AMOUNT * NIGHTS_BOOKED
    ) AS ROOM_VALUE,
    SUM(CLEANING_FEE)
        AS TOTAL_CLEANING_FEE,
    SUM(SERVICE_FEE)
        AS TOTAL_SERVICE_FEE,
    SUM(
        BOOKING_AMOUNT * NIGHTS_BOOKED
        + CLEANING_FEE
        + SERVICE_FEE
    ) AS TOTAL_BOOKING_VALUE
FROM BOOKINGS
GROUP BY 1
ORDER BY 1;

-- ==================================================
-- 9. COPY LOAD HISTORY
-- ==================================================
SELECT
    FILE_NAME,
    TABLE_NAME,
    LAST_LOAD_TIME,
    ROW_COUNT,
    ROW_PARSED,
    STATUS,
    ERROR_COUNT,
    FIRST_ERROR_MESSAGE
FROM INFORMATION_SCHEMA.LOAD_HISTORY
WHERE SCHEMA_NAME = 'STAGING'
ORDER BY LAST_LOAD_TIME DESC;

-- ==================================================
-- 10. CURRENT INGESTION QUARANTINE DETAILS
-- ==================================================
SELECT *
FROM QUARANTINE.INGESTION_ERRORS
WHERE LOAD_QUERY_ID IN (
    $HOSTS_LOAD_ID,
    $LISTINGS_LOAD_ID,
    $BOOKINGS_LOAD_ID
)
ORDER BY
    SOURCE_TABLE,
    SOURCE_FILE_NAME,
    SOURCE_LINE_NUMBER;

-- ==================================================
-- 11. DATA PREVIEW
-- ==================================================
SELECT * FROM HOSTS LIMIT 10;

SELECT * FROM LISTINGS LIMIT 10;

SELECT * FROM BOOKINGS LIMIT 10;

-- ==================================================
-- 12. RESET SESSION QUERY TAG
-- ==================================================
ALTER SESSION UNSET QUERY_TAG;