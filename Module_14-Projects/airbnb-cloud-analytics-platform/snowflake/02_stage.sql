-- ==================================================
-- 02_stage.sql
-- AIRBNB CLOUD ANALYTICS PLATFORM
-- Storage Integration, File Format and External Stage
-- Environment: Development
-- ==================================================

-- ==================================================
-- 1. STORAGE INTEGRATION
-- ==================================================
USE ROLE ACCOUNTADMIN;

CREATE STORAGE INTEGRATION IF NOT EXISTS AIRBNB_S3_INTEGRATION
    TYPE = EXTERNAL_STAGE
    STORAGE_PROVIDER = 'S3'
    ENABLED = TRUE
    STORAGE_AWS_ROLE_ARN =
        'arn:aws:iam::502244072893:role/airbnb-snowflake-s3-role'
    STORAGE_ALLOWED_LOCATIONS = (
        's3://airbnb-dev-source-data-ap-south-1/landing/'
    )
    COMMENT = 'Airbnb S3 source storage integration';

-- Retrieve Snowflake IAM user ARN and external ID
DESC INTEGRATION AIRBNB_S3_INTEGRATION;

-- Grant integration access
GRANT USAGE ON INTEGRATION AIRBNB_S3_INTEGRATION
    TO ROLE SYSADMIN;

-- ==================================================
-- IMPORTANT:
-- Complete the AWS IAM role trust relationship
-- before testing the external stage.
-- ==================================================

-- ==================================================
-- 2. SET EXECUTION CONTEXT
-- ==================================================
USE ROLE SYSADMIN;
USE WAREHOUSE AIRBNB_DEV_WH;
USE DATABASE AIRBNB_DEV_DB;
USE SCHEMA STAGING;

-- ==================================================
-- 3. CSV FILE FORMAT
-- ==================================================
CREATE FILE FORMAT IF NOT EXISTS AIRBNB_CSV_FORMAT
    TYPE = CSV
    COMPRESSION = AUTO
    FIELD_DELIMITER = ','
    RECORD_DELIMITER = '\n'
    SKIP_HEADER = 1
    FIELD_OPTIONALLY_ENCLOSED_BY = '"'
    TRIM_SPACE = TRUE
    EMPTY_FIELD_AS_NULL = TRUE
    NULL_IF = ('NULL', 'null', '')
    ERROR_ON_COLUMN_COUNT_MISMATCH = TRUE
    DATE_FORMAT = 'YYYY-MM-DD'
    TIMESTAMP_FORMAT = 'YYYY-MM-DD HH24:MI:SS'
    ENCODING = 'UTF8'
    COMMENT = 'CSV format for Airbnb source datasets';

-- ==================================================
-- 4. EXTERNAL STAGE
-- ==================================================
CREATE STAGE IF NOT EXISTS AIRBNB_S3_STAGE
    URL = 's3://airbnb-dev-source-data-ap-south-1/landing/'
    STORAGE_INTEGRATION = AIRBNB_S3_INTEGRATION
    FILE_FORMAT = AIRBNB_CSV_FORMAT
    COMMENT = 'Airbnb source CSV landing stage';

-- ==================================================
-- 5. VALIDATE STORAGE OBJECTS
-- ==================================================
DESC FILE FORMAT AIRBNB_CSV_FORMAT;

DESC STAGE AIRBNB_S3_STAGE;

SHOW STAGES IN SCHEMA STAGING;

-- ==================================================
-- 6. VALIDATE S3 CONNECTIVITY
-- ==================================================
LIST @AIRBNB_S3_STAGE;

LIST @AIRBNB_S3_STAGE/hosts/;

LIST @AIRBNB_S3_STAGE/listings/;

LIST @AIRBNB_S3_STAGE/bookings/;

-- ==================================================
-- 7. PREVIEW HOSTS SOURCE DATA
-- ==================================================
SELECT
    $1 AS HOST_ID,
    $2 AS HOST_NAME,
    $3 AS HOST_SINCE,
    $4 AS IS_SUPERHOST,
    $5 AS RESPONSE_RATE,
    $6 AS CREATED_AT,
    METADATA$FILENAME AS SOURCE_FILE_NAME,
    METADATA$FILE_ROW_NUMBER AS SOURCE_ROW_NUMBER,
    METADATA$FILE_CONTENT_KEY AS SOURCE_FILE_HASH,
    METADATA$FILE_LAST_MODIFIED AS SOURCE_FILE_MODIFIED_AT
FROM @AIRBNB_S3_STAGE/hosts/
LIMIT 10;

-- ==================================================
-- 8. PREVIEW LISTINGS SOURCE DATA
-- ==================================================
SELECT
    $1 AS LISTING_ID,
    $2 AS HOST_ID,
    $3 AS PROPERTY_TYPE,
    $4 AS ROOM_TYPE,
    $5 AS CITY,
    $6 AS COUNTRY,
    $7 AS ACCOMMODATES,
    $8 AS BEDROOMS,
    $9 AS BATHROOMS,
    $10 AS PRICE_PER_NIGHT,
    $11 AS CREATED_AT,
    METADATA$FILENAME AS SOURCE_FILE_NAME,
    METADATA$FILE_ROW_NUMBER AS SOURCE_ROW_NUMBER,
    METADATA$FILE_CONTENT_KEY AS SOURCE_FILE_HASH,
    METADATA$FILE_LAST_MODIFIED AS SOURCE_FILE_MODIFIED_AT
FROM @AIRBNB_S3_STAGE/listings/
LIMIT 10;

-- ==================================================
-- 9. PREVIEW BOOKINGS SOURCE DATA
-- ==================================================
SELECT
    $1 AS BOOKING_ID,
    $2 AS LISTING_ID,
    $3 AS BOOKING_DATE,
    $4 AS NIGHTS_BOOKED,
    $5 AS BOOKING_AMOUNT,
    $6 AS CLEANING_FEE,
    $7 AS SERVICE_FEE,
    $8 AS BOOKING_STATUS,
    $9 AS CREATED_AT,
    METADATA$FILENAME AS SOURCE_FILE_NAME,
    METADATA$FILE_ROW_NUMBER AS SOURCE_ROW_NUMBER,
    METADATA$FILE_CONTENT_KEY AS SOURCE_FILE_HASH,
    METADATA$FILE_LAST_MODIFIED AS SOURCE_FILE_MODIFIED_AT
FROM @AIRBNB_S3_STAGE/bookings/
LIMIT 10;

-- ==================================================
-- END OF STAGE CONFIGURATION
-- ==================================================