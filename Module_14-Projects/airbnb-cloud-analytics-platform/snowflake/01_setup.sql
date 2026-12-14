-- ==================================================
-- AIRBNB CLOUD ANALYTICS PLATFORM
-- Environment: Development
-- ==================================================

USE ROLE SYSADMIN;

-- ==================================================
-- 1. WAREHOUSE CREATION
-- ==================================================
CREATE WAREHOUSE IF NOT EXISTS AIRBNB_DEV_WH
    WAREHOUSE_SIZE = 'XSMALL'
    AUTO_SUSPEND = 60
    AUTO_RESUME = TRUE
    INITIALLY_SUSPENDED = TRUE;

USE WAREHOUSE AIRBNB_DEV_WH;

-- ==================================================
-- 2. DATABASE CREATION
-- ==================================================
CREATE DATABASE IF NOT EXISTS AIRBNB_DEV_DB;

USE DATABASE AIRBNB_DEV_DB;

-- ==================================================
-- 3. SCHEMA CREATION
-- ==================================================
CREATE SCHEMA IF NOT EXISTS STAGING;

CREATE SCHEMA IF NOT EXISTS BRONZE;

CREATE SCHEMA IF NOT EXISTS VALIDATION;

CREATE SCHEMA IF NOT EXISTS SILVER;

CREATE SCHEMA IF NOT EXISTS QUARANTINE;

CREATE SCHEMA IF NOT EXISTS GOLD;

CREATE SCHEMA IF NOT EXISTS MONITORING;

CREATE SCHEMA IF NOT EXISTS SERVING;

-- ==================================================
-- 4. STAGING LAYER
-- Business constraints are intentionally omitted.
-- Data quality validation happens downstream.
-- ==================================================
USE SCHEMA STAGING;

-- ==================================================
-- 4.1 HOSTS TABLE
-- Grain: One incoming host record/version
-- ==================================================
CREATE TABLE IF NOT EXISTS HOSTS (
    HOST_ID          NUMBER(38, 0),
    HOST_NAME        VARCHAR(255),
    HOST_SINCE       DATE,
    IS_SUPERHOST     BOOLEAN,
    RESPONSE_RATE    NUMBER(5, 2),
    CREATED_AT       TIMESTAMP_NTZ,
    INGESTED_AT      TIMESTAMP_LTZ
);

-- ==================================================
-- 4.2 LISTINGS TABLE
-- Grain: One incoming listing record/version
-- ==================================================
CREATE TABLE IF NOT EXISTS LISTINGS (
    LISTING_ID       NUMBER(38, 0),
    HOST_ID          NUMBER(38, 0),
    PROPERTY_TYPE    VARCHAR(100),
    ROOM_TYPE        VARCHAR(100),
    CITY             VARCHAR(100),
    COUNTRY          VARCHAR(100),
    ACCOMMODATES     NUMBER(10, 0),
    BEDROOMS         NUMBER(10, 0),
    BATHROOMS        NUMBER(5, 2),
    PRICE_PER_NIGHT  NUMBER(12, 2),
    CREATED_AT       TIMESTAMP_NTZ,
    INGESTED_AT      TIMESTAMP_LTZ
);

-- ==================================================
-- 4.3 BOOKINGS TABLE
-- Grain: One incoming booking record/version
-- ==================================================
CREATE TABLE IF NOT EXISTS BOOKINGS (
    BOOKING_ID       NUMBER(38, 0),
    LISTING_ID       NUMBER(38, 0),
    BOOKING_DATE     DATE,
    NIGHTS_BOOKED    NUMBER(10, 0),
    BOOKING_AMOUNT   NUMBER(12, 2),
    CLEANING_FEE     NUMBER(12, 2),
    SERVICE_FEE      NUMBER(12, 2),
    BOOKING_STATUS   VARCHAR(50),
    CREATED_AT       TIMESTAMP_NTZ,
    INGESTED_AT      TIMESTAMP_LTZ
);

USE SCHEMA QUARANTINE;

CREATE TABLE IF NOT EXISTS INGESTION_ERRORS (
    LOAD_QUERY_ID       VARCHAR NOT NULL,
    SOURCE_TABLE        VARCHAR NOT NULL,
    SOURCE_FILE_NAME    VARCHAR,
    SOURCE_LINE_NUMBER  NUMBER,
    ERROR_CATEGORY      VARCHAR,
    ERROR_CODE          NUMBER,
    ERROR_MESSAGE       VARCHAR,
    REJECTED_RECORD     VARCHAR,
    QUARANTINED_AT      TIMESTAMP_LTZ
                        DEFAULT CURRENT_TIMESTAMP()
);

-- ==================================================
-- 5. VALIDATE INFRASTRUCTURE
-- ==================================================
SHOW WAREHOUSES LIKE 'AIRBNB_DEV_WH';

SHOW SCHEMAS IN DATABASE AIRBNB_DEV_DB;

SHOW TABLES IN SCHEMA AIRBNB_DEV_DB.STAGING;

DESC TABLE AIRBNB_DEV_DB.STAGING.HOSTS;

DESC TABLE AIRBNB_DEV_DB.STAGING.LISTINGS;

DESC TABLE AIRBNB_DEV_DB.STAGING.BOOKINGS;