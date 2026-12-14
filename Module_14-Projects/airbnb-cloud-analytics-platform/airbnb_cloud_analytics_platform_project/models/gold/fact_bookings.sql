WITH bookings AS (
    SELECT
        BOOKING_ID,
        LISTING_ID,
        BOOKING_DATE,
        BOOKING_STATUS,
        TOTAL_AMOUNT,
        CLEANING_FEE,
        SERVICE_FEE,
        CREATED_AT
    FROM {{ ref('silver_bookings') }}
),

-- Identify the first historical version of each listing
dim_listings AS (
    SELECT
        *,
        ROW_NUMBER() OVER (
            PARTITION BY LISTING_ID
            ORDER BY DBT_VALID_FROM, DBT_SCD_ID
        ) AS VERSION_NUMBER
    FROM {{ ref('dim_listings') }}
),

-- Identify the first historical version of each host
dim_hosts AS (
    SELECT
        *,
        ROW_NUMBER() OVER (
            PARTITION BY HOST_ID
            ORDER BY DBT_VALID_FROM, DBT_SCD_ID
        ) AS VERSION_NUMBER
    FROM {{ ref('dim_hosts') }}
),

dim_date AS (
    SELECT *
    FROM {{ ref('dim_date') }}
),

-- Resolve historical and inferred dimension keys
final AS (
    SELECT
        -- Business key
        b.BOOKING_ID,
        -- Dimension surrogate keys
        l.DBT_SCD_ID AS LISTING_SK,
        h.DBT_SCD_ID AS HOST_SK,
        d.DATE_KEY,
        -- Business reference keys
        b.LISTING_ID,
        l.HOST_ID,
        -- Transaction attributes
        b.BOOKING_DATE,
        b.BOOKING_STATUS,
        -- Financial measures
        b.TOTAL_AMOUNT,
        b.CLEANING_FEE,
        b.SERVICE_FEE,
        1 AS BOOKING_COUNT,
        -- Listing lookup quality
        CASE
            WHEN l.DBT_SCD_ID IS NULL
                THEN 'UNKNOWN'
            WHEN b.BOOKING_DATE < l.DBT_VALID_FROM
                THEN 'INFERRED_MATCH'
            ELSE 'HISTORICAL_MATCH'
        END AS LISTING_MATCH_STATUS,
        -- Host lookup quality
        CASE
            WHEN h.DBT_SCD_ID IS NULL
                THEN 'UNKNOWN'
            WHEN b.BOOKING_DATE < h.DBT_VALID_FROM
                OR b.BOOKING_DATE < l.DBT_VALID_FROM
                THEN 'INFERRED_MATCH'
            ELSE 'HISTORICAL_MATCH'
        END AS HOST_MATCH_STATUS,
        -- Metadata
        b.CREATED_AT,
        CURRENT_TIMESTAMP() AS DW_LOADED_AT
    FROM bookings AS b
    LEFT JOIN dim_listings AS l
        ON b.LISTING_ID = l.LISTING_ID
        AND (
            -- Condition 1: Historical version available
            (
                b.BOOKING_DATE >= l.DBT_VALID_FROM
                AND b.BOOKING_DATE < COALESCE(
                    l.DBT_VALID_TO,
                    '9999-12-31'::TIMESTAMP_NTZ
                )
            )
            OR
            -- Condition 2: Booking predates snapshot history
            (
                l.VERSION_NUMBER = 1
                AND b.BOOKING_DATE < l.DBT_VALID_FROM
            )
        )
    LEFT JOIN dim_hosts AS h
        ON l.HOST_ID = h.HOST_ID
        AND (
            -- Condition 1: Historical version available
            (
                b.BOOKING_DATE >= h.DBT_VALID_FROM
                AND b.BOOKING_DATE < COALESCE(
                    h.DBT_VALID_TO,
                    '9999-12-31'::TIMESTAMP_NTZ
                )
            )
            OR
            -- Condition 2: Booking predates snapshot history
            (
                h.VERSION_NUMBER = 1
                AND b.BOOKING_DATE < h.DBT_VALID_FROM
            )
        )
    LEFT JOIN dim_date AS d
        ON b.BOOKING_DATE::DATE = d.FULL_DATE
)

SELECT *
FROM final