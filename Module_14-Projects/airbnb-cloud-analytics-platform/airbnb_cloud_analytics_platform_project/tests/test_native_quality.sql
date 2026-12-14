-- Validate source ingestion, classification and business record quality.

{{ config(severity='error', tags=['native_quality']) }}

{% set entities = {
    'hosts': 'HOST_ID',
    'listings': 'LISTING_ID',
    'bookings': 'BOOKING_ID'
} %}

WITH violations AS (
    {% for entity, key in entities.items() %}

        -- 1. Ingestion batch reconciliation

        SELECT
            '{{ entity | upper }}' AS ENTITY,
            'INGESTION_COMPLETENESS' AS CHECK_NAME,
            s.INGESTED_AT::VARCHAR AS BUSINESS_KEY,
            ABS(
                s.RECORD_COUNT - COALESCE(b.RECORD_COUNT, 0)
            ) AS FAILURE_COUNT,
            'Staging and Bronze ingestion counts differ' AS FAILURE_REASON
        FROM (
            SELECT
                INGESTED_AT,
                COUNT(*) AS RECORD_COUNT
            FROM {{ source('staging', entity) }}
            GROUP BY INGESTED_AT
        ) s
        LEFT JOIN (
            SELECT
                INGESTED_AT,
                COUNT(*) AS RECORD_COUNT
            FROM {{ ref('bronze_' ~ entity) }}
            GROUP BY INGESTED_AT
        ) b
            ON s.INGESTED_AT = b.INGESTED_AT
        WHERE s.RECORD_COUNT <> COALESCE(b.RECORD_COUNT, 0)

        UNION ALL

        -- 2. Missing ingestion timestamps

        SELECT
            '{{ entity | upper }}',
            'INGESTION_TIMESTAMP',
            NULL::VARCHAR,
            COUNT(*),
            'Missing ingestion timestamp'
        FROM {{ source('staging', entity) }}
        WHERE INGESTED_AT IS NULL
        HAVING COUNT(*) > 0

        UNION ALL

        SELECT
            '{{ entity | upper }}',
            'BRONZE_INGESTION_TIMESTAMP',
            NULL::VARCHAR,
            COUNT(*),
            'Missing Bronze ingestion timestamp'
        FROM {{ ref('bronze_' ~ entity) }}
        WHERE INGESTED_AT IS NULL
        HAVING COUNT(*) > 0

        UNION ALL

        -- 3. Bronze to Validation reconciliation

        SELECT
            '{{ entity | upper }}',
            'VALIDATION_COMPLETENESS',
            NULL::VARCHAR,
            ABS(b.RECORD_COUNT - v.RECORD_COUNT),
            'Bronze and Validation record counts differ'
        FROM (
            SELECT COUNT(*) AS RECORD_COUNT
            FROM {{ ref('bronze_' ~ entity) }}
        ) b
        CROSS JOIN (
            SELECT COUNT(*) AS RECORD_COUNT
            FROM {{ ref('validate_' ~ entity) }}
        ) v
        WHERE b.RECORD_COUNT <> v.RECORD_COUNT

        UNION ALL

        -- 4. Supported data quality status

        SELECT
            '{{ entity | upper }}',
            'DQ_STATUS_VALIDITY',
            {{ key }}::VARCHAR,
            1,
            'Unsupported data quality classification'
        FROM {{ ref('validate_' ~ entity) }}
        WHERE DQ_STATUS IS NULL
            OR DQ_STATUS NOT IN (
                'VALID',
                'REJECTED',
                'SUPERSEDED'
            )

        UNION ALL

        -- 5. Failure reason consistency

        SELECT
            '{{ entity | upper }}',
            'DQ_REASON_CONSISTENCY',
            {{ key }}::VARCHAR,
            1,
            'Data quality status and failure reasons disagree'
        FROM {{ ref('validate_' ~ entity) }}
        WHERE (
            DQ_STATUS = 'VALID'
            AND (
                DQ_FAILURE_REASONS IS NULL
                OR ARRAY_SIZE(DQ_FAILURE_REASONS) <> 0
            )
        )
        OR (
            DQ_STATUS = 'REJECTED'
            AND (
                DQ_FAILURE_REASONS IS NULL
                OR ARRAY_SIZE(DQ_FAILURE_REASONS) = 0
            )
        )

        UNION ALL

        -- 6. Accepted business key uniqueness

        SELECT
            '{{ entity | upper }}',
            'ACCEPTED_KEY_UNIQUENESS',
            {{ key }}::VARCHAR,
            COUNT(*),
            'Duplicate or missing accepted business key'
        FROM {{ ref('validate_' ~ entity) }}
        WHERE DQ_STATUS = 'VALID'
        GROUP BY {{ key }}
        HAVING COUNT(*) > 1
            OR {{ key }} IS NULL

        UNION ALL

        -- 7. Latest source version eligibility

        SELECT
            '{{ entity | upper }}',
            'LATEST_VERSION_SELECTION',
            {{ key }}::VARCHAR,
            1,
            'Invalid source version accepted'
        FROM {{ ref('validate_' ~ entity) }}
        WHERE DQ_STATUS = 'VALID'
            AND (
                CREATED_AT IS NULL
                OR DQ_VERSION_RANK IS DISTINCT FROM 1
                OR DQ_VERSION_COUNT IS DISTINCT FROM 1
                OR DQ_DUPLICATE_RANK IS DISTINCT FROM 1
            )

        UNION ALL

        -- 8. Quarantine reconciliation

        SELECT
            '{{ entity | upper }}',
            'QUARANTINE_RECONCILIATION',
            NULL::VARCHAR,
            ABS(v.RECORD_COUNT - q.RECORD_COUNT),
            'Rejected and quarantined record counts differ'
        FROM (
            SELECT COUNT(*) AS RECORD_COUNT
            FROM {{ ref('validate_' ~ entity) }}
            WHERE DQ_STATUS = 'REJECTED'
        ) v
        CROSS JOIN (
            SELECT COUNT(*) AS RECORD_COUNT
            FROM {{ ref('quarantine_' ~ entity) }}
        ) q
        WHERE v.RECORD_COUNT <> q.RECORD_COUNT

        UNION ALL

        -- 9. Quarantine classification integrity

        SELECT
            '{{ entity | upper }}',
            'QUARANTINE_STATUS',
            {{ key }}::VARCHAR,
            1,
            'Non-rejected record found in Quarantine'
        FROM {{ ref('quarantine_' ~ entity) }}
        WHERE DQ_STATUS IS DISTINCT FROM 'REJECTED'

        UNION ALL

    {% endfor %}

    -- 10. Host business quality

    SELECT
        'HOSTS',
        'HOST_BUSINESS_VALIDITY',
        HOST_ID::VARCHAR,
        1,
        'Invalid host attributes accepted'
    FROM {{ ref('validate_hosts') }}
    WHERE DQ_STATUS = 'VALID'
        AND (
            HOST_NAME IS NULL
            OR TRIM(HOST_NAME) = ''
            OR HOST_SINCE IS NULL
            OR IS_SUPERHOST IS NULL
            OR RESPONSE_RATE IS NULL
            OR RESPONSE_RATE NOT BETWEEN 0 AND 100
        )

    UNION ALL

    -- 11. Listing business quality

    SELECT
        'LISTINGS',
        'LISTING_BUSINESS_VALIDITY',
        LISTING_ID::VARCHAR,
        1,
        'Invalid listing attributes accepted'
    FROM {{ ref('validate_listings') }}
    WHERE DQ_STATUS = 'VALID'
        AND (
            HOST_ID IS NULL
            OR PROPERTY_TYPE IS NULL
            OR ROOM_TYPE IS NULL
            OR CITY IS NULL
            OR COUNTRY IS NULL
            OR ACCOMMODATES IS NULL
            OR ACCOMMODATES <= 0
            OR BEDROOMS IS NULL
            OR BEDROOMS < 0
            OR BATHROOMS IS NULL
            OR BATHROOMS < 0
            OR PRICE_PER_NIGHT IS NULL
            OR PRICE_PER_NIGHT <= 0
        )

    UNION ALL

    -- 12. Booking business and financial quality

    SELECT
        'BOOKINGS',
        'BOOKING_BUSINESS_VALIDITY',
        BOOKING_ID::VARCHAR,
        1,
        'Invalid booking attributes or financial values accepted'
    FROM {{ ref('validate_bookings') }}
    WHERE DQ_STATUS = 'VALID'
        AND (
            LISTING_ID IS NULL
            OR BOOKING_DATE IS NULL
            OR BOOKING_STATUS IS NULL
            OR LOWER(TRIM(BOOKING_STATUS)) NOT IN (
                'confirmed',
                'cancelled',
                'pending'
            )
            OR NIGHTS_BOOKED IS NULL
            OR NIGHTS_BOOKED <= 0
            OR BOOKING_AMOUNT IS NULL
            OR BOOKING_AMOUNT <= 0
            OR CLEANING_FEE IS NULL
            OR CLEANING_FEE < 0
            OR SERVICE_FEE IS NULL
            OR SERVICE_FEE < 0
            OR ABS(
                SERVICE_FEE
                - ROUND(NIGHTS_BOOKED * BOOKING_AMOUNT * 0.12, 2)
            ) > 0.01
        )

    UNION ALL

    -- 13. Listing to Host referential integrity

    SELECT
        'LISTINGS',
        'HOST_REFERENTIAL_INTEGRITY',
        l.LISTING_ID::VARCHAR,
        1,
        'Accepted listing references an invalid host'
    FROM {{ ref('validate_listings') }} l
    WHERE l.DQ_STATUS = 'VALID'
        AND NOT EXISTS (
            SELECT 1
            FROM {{ ref('validate_hosts') }} h
            WHERE h.HOST_ID = l.HOST_ID
                AND h.DQ_STATUS = 'VALID'
        )

    UNION ALL

    -- 14. Booking to Listing referential integrity

    SELECT
        'BOOKINGS',
        'LISTING_REFERENTIAL_INTEGRITY',
        b.BOOKING_ID::VARCHAR,
        1,
        'Accepted booking references an invalid listing'
    FROM {{ ref('validate_bookings') }} b
    WHERE b.DQ_STATUS = 'VALID'
        AND NOT EXISTS (
            SELECT 1
            FROM {{ ref('validate_listings') }} l
            WHERE l.LISTING_ID = b.LISTING_ID
                AND l.DQ_STATUS = 'VALID'
        )
)
SELECT *
FROM violations