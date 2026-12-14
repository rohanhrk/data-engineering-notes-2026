-- Validate accepted record reconciliation and Silver transformations.

{{ config(severity='error', tags=['silver_transformation']) }}

{% set entities = {
    'hosts': 'HOST_ID',
    'listings': 'LISTING_ID',
    'bookings': 'BOOKING_ID'
} %}

WITH violations AS (
    {% for entity, key in entities.items() %}

        -- 1. Validation to Silver key reconciliation

        SELECT
            '{{ entity | upper }}' AS ENTITY,
            'ACCEPTED_RECORD_RECONCILIATION' AS CHECK_NAME,
            COALESCE(
                v.{{ key }}::VARCHAR,
                s.{{ key }}::VARCHAR
            ) AS BUSINESS_KEY,
            1 AS FAILURE_COUNT,
            'Missing, unexpected or duplicate Silver record' AS FAILURE_REASON
        FROM (
            SELECT
                {{ key }},
                COUNT(*) AS RECORD_COUNT
            FROM {{ ref('validate_' ~ entity) }}
            WHERE DQ_STATUS = 'VALID'
            GROUP BY {{ key }}
        ) v
        FULL OUTER JOIN (
            SELECT
                {{ key }},
                COUNT(*) AS RECORD_COUNT
            FROM {{ ref('silver_' ~ entity) }}
            GROUP BY {{ key }}
        ) s
            ON v.{{ key }} = s.{{ key }}
        WHERE COALESCE(v.RECORD_COUNT, 0) <> 1
            OR COALESCE(s.RECORD_COUNT, 0) <> 1

        UNION ALL

    {% endfor %}

    -- 2. Host transformations

    SELECT
        'HOSTS',
        'HOST_TRANSFORMATION',
        s.HOST_ID::VARCHAR,
        1,
        'Host transformation differs from expected output'
    FROM {{ ref('silver_hosts') }} s
    INNER JOIN {{ ref('validate_hosts') }} v
        ON s.HOST_ID = v.HOST_ID
        AND v.DQ_STATUS = 'VALID'
    WHERE s.HOST_NAME IS DISTINCT FROM REPLACE(
            v.HOST_NAME, ' ', '_'
        )
        OR s.HOST_SINCE IS DISTINCT FROM v.HOST_SINCE
        OR s.IS_SUPERHOST IS DISTINCT FROM v.IS_SUPERHOST
        OR s.RESPONSE_RATE IS DISTINCT FROM v.RESPONSE_RATE
        OR s.CREATED_AT IS DISTINCT FROM v.CREATED_AT
        OR s.RESPONSE_RATE_QUALITY IS DISTINCT FROM (
            CASE
                WHEN v.RESPONSE_RATE > 95 THEN 'VERY GOOD'
                WHEN v.RESPONSE_RATE > 80 THEN 'GOOD'
                WHEN v.RESPONSE_RATE > 60 THEN 'FAIR'
                ELSE 'POOR'
            END
        )

    UNION ALL

    -- 3. Listing transformations

    SELECT
        'LISTINGS',
        'LISTING_TRANSFORMATION',
        s.LISTING_ID::VARCHAR,
        1,
        'Listing attributes differ from accepted source'
    FROM {{ ref('silver_listings') }} s
    INNER JOIN {{ ref('validate_listings') }} v
        ON s.LISTING_ID = v.LISTING_ID
        AND v.DQ_STATUS = 'VALID'
    WHERE s.HOST_ID IS DISTINCT FROM v.HOST_ID
        OR s.PROPERTY_TYPE IS DISTINCT FROM v.PROPERTY_TYPE
        OR s.ROOM_TYPE IS DISTINCT FROM v.ROOM_TYPE
        OR s.CITY IS DISTINCT FROM v.CITY
        OR s.COUNTRY IS DISTINCT FROM v.COUNTRY
        OR s.ACCOMMODATES IS DISTINCT FROM v.ACCOMMODATES
        OR s.BEDROOMS IS DISTINCT FROM v.BEDROOMS
        OR s.BATHROOMS IS DISTINCT FROM v.BATHROOMS
        OR s.CREATED_AT IS DISTINCT FROM v.CREATED_AT
        OR s.TAG IS NULL

    UNION ALL

    -- 4. Booking transformations and financial calculations

    SELECT
        'BOOKINGS',
        'BOOKING_TRANSFORMATION',
        s.BOOKING_ID::VARCHAR,
        1,
        'Booking transformation or financial calculation mismatch'
    FROM {{ ref('silver_bookings') }} s
    INNER JOIN {{ ref('validate_bookings') }} v
        ON s.BOOKING_ID = v.BOOKING_ID
        AND v.DQ_STATUS = 'VALID'
    WHERE s.LISTING_ID IS DISTINCT FROM v.LISTING_ID
        OR s.BOOKING_DATE IS DISTINCT FROM v.BOOKING_DATE
        OR s.BOOKING_STATUS IS DISTINCT FROM LOWER(
            TRIM(v.BOOKING_STATUS)
        )
        OR s.NIGHTS_BOOKED IS DISTINCT FROM v.NIGHTS_BOOKED
        OR s.BOOKING_AMOUNT IS DISTINCT FROM v.BOOKING_AMOUNT
        OR s.CLEANING_FEE IS DISTINCT FROM v.CLEANING_FEE
        OR s.SERVICE_FEE IS DISTINCT FROM v.SERVICE_FEE
        OR s.CREATED_AT IS DISTINCT FROM v.CREATED_AT
        OR s.TOTAL_AMOUNT IS NULL
        OR v.NIGHTS_BOOKED IS NULL
        OR v.BOOKING_AMOUNT IS NULL
        OR ABS(
            s.TOTAL_AMOUNT
            - ROUND(v.NIGHTS_BOOKED * v.BOOKING_AMOUNT, 2)
        ) > 0.01
)
SELECT *
FROM violations