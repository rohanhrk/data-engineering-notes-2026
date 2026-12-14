-- Validate dimensional modelling, fact integrity and serving reconciliation.

{{ config(severity='error', tags=['gold_transformation']) }}

{% set dimensions = {
    'hosts': 'HOST_ID',
    'listings': 'LISTING_ID',
    'bookings': 'BOOKING_ID'
} %}

{% set fact_dimensions = [
    {
        'name': 'listings',
        'key': 'LISTING_ID',
        'sk': 'LISTING_SK',
        'status': 'LISTING_MATCH_STATUS'
    },
    {
        'name': 'hosts',
        'key': 'HOST_ID',
        'sk': 'HOST_SK',
        'status': 'HOST_MATCH_STATUS'
    }
] %}

WITH violations AS (
    {% for entity, key in dimensions.items() %}

        -- 1. SCD Type 2 validity periods

        SELECT
            '{{ entity | upper }}' AS ENTITY,
            'SCD_VALIDITY_PERIOD' AS CHECK_NAME,
            {{ key }}::VARCHAR AS BUSINESS_KEY,
            1 AS FAILURE_COUNT,
            'Invalid dimension key or validity period' AS FAILURE_REASON
        FROM {{ ref('dim_' ~ entity) }}
        WHERE {{ key }} IS NULL
            OR DBT_SCD_ID IS NULL
            OR DBT_VALID_FROM IS NULL
            OR DBT_VALID_TO IS NULL
            OR DBT_VALID_FROM >= DBT_VALID_TO

        UNION ALL

        -- 2. Surrogate key uniqueness

        SELECT
            '{{ entity | upper }}',
            'SURROGATE_KEY_UNIQUENESS',
            DBT_SCD_ID::VARCHAR,
            COUNT(*),
            'Duplicate dimension surrogate key'
        FROM {{ ref('dim_' ~ entity) }}
        GROUP BY DBT_SCD_ID
        HAVING COUNT(*) > 1

        UNION ALL

        -- 3. Overlapping SCD Type 2 versions

        SELECT
            '{{ entity | upper }}',
            'SCD_PERIOD_OVERLAP',
            {{ key }}::VARCHAR,
            1,
            'Overlapping dimension validity periods'
        FROM (
            SELECT
                {{ key }},
                DBT_VALID_FROM,
                MAX(DBT_VALID_TO) OVER (
                    PARTITION BY {{ key }}
                    ORDER BY DBT_VALID_FROM, DBT_SCD_ID
                    ROWS BETWEEN UNBOUNDED PRECEDING
                        AND 1 PRECEDING
                ) AS PREVIOUS_MAX_VALID_TO
            FROM {{ ref('dim_' ~ entity) }}
        )
        WHERE DBT_VALID_FROM < PREVIOUS_MAX_VALID_TO

        UNION ALL

        -- 4. Silver to current dimension reconciliation

        SELECT
            '{{ entity | upper }}',
            'CURRENT_DIMENSION_RECONCILIATION',
            COALESCE(
                s.{{ key }}::VARCHAR,
                d.{{ key }}::VARCHAR
            ),
            1,
            'Missing, duplicate or stale current dimension'
        FROM {{ ref('silver_' ~ entity) }} s
        FULL OUTER JOIN (
            SELECT
                {{ key }},
                COUNT(*) AS CURRENT_COUNT
            FROM {{ ref('dim_' ~ entity) }}
            WHERE DBT_VALID_TO::DATE = '9999-12-31'::DATE
            GROUP BY {{ key }}
        ) d
            ON s.{{ key }} = d.{{ key }}
        WHERE s.{{ key }} IS NULL
            OR d.{{ key }} IS NULL
            OR d.CURRENT_COUNT <> 1

        UNION ALL

    {% endfor %}

    -- 5. Date dimension completeness

    SELECT
        'DIM_DATE',
        'DATE_DIMENSION_COMPLETENESS',
        NULL::VARCHAR,
        1,
        'Date dimension does not cover the expected calendar range'
    FROM {{ ref('dim_date') }}
    HAVING COUNT(*) <> 18628
        OR COUNT(DISTINCT FULL_DATE) <> 18628
        OR COUNT(DISTINCT DATE_KEY) <> 18628
        OR MIN(FULL_DATE) IS DISTINCT FROM '2000-01-01'::DATE
        OR MAX(FULL_DATE) IS DISTINCT FROM '2050-12-31'::DATE

    UNION ALL

    -- 6. Date dimension key validity

    SELECT
        'DIM_DATE',
        'DATE_KEY_VALIDITY',
        DATE_KEY::VARCHAR,
        1,
        'Date key does not match the calendar date'
    FROM {{ ref('dim_date') }}
    WHERE DATE_KEY IS NULL
        OR FULL_DATE IS NULL
        OR DATE_KEY IS DISTINCT FROM TO_NUMBER(
            TO_CHAR(FULL_DATE, 'YYYYMMDD')
        )

    UNION ALL

    -- 7. Fact grain and booking completeness

    SELECT
        'BOOKINGS',
        'FACT_GRAIN_RECONCILIATION',
        COALESCE(
            s.BOOKING_ID::VARCHAR,
            f.BOOKING_ID::VARCHAR
        ),
        1,
        'Missing, unexpected or duplicate fact booking'
    FROM (
        SELECT
            BOOKING_ID,
            COUNT(*) AS RECORD_COUNT
        FROM {{ ref('silver_bookings') }}
        GROUP BY BOOKING_ID
    ) s
    FULL OUTER JOIN (
        SELECT
            BOOKING_ID,
            COUNT(*) AS RECORD_COUNT
        FROM {{ ref('fact_bookings') }}
        GROUP BY BOOKING_ID
    ) f
        ON s.BOOKING_ID = f.BOOKING_ID
    WHERE COALESCE(s.RECORD_COUNT, 0) <> 1
        OR COALESCE(f.RECORD_COUNT, 0) <> 1

    UNION ALL

    -- 8. Fact financial and attribute reconciliation

    SELECT
        'BOOKINGS',
        'FACT_TRANSFORMATION',
        f.BOOKING_ID::VARCHAR,
        1,
        'Fact attributes or financial measures differ from Silver'
    FROM {{ ref('fact_bookings') }} f
    INNER JOIN {{ ref('silver_bookings') }} s
        ON f.BOOKING_ID = s.BOOKING_ID
    WHERE f.LISTING_ID IS DISTINCT FROM s.LISTING_ID
        OR f.BOOKING_DATE IS DISTINCT FROM s.BOOKING_DATE
        OR f.BOOKING_STATUS IS DISTINCT FROM s.BOOKING_STATUS
        OR f.TOTAL_AMOUNT IS DISTINCT FROM s.TOTAL_AMOUNT
        OR f.CLEANING_FEE IS DISTINCT FROM s.CLEANING_FEE
        OR f.SERVICE_FEE IS DISTINCT FROM s.SERVICE_FEE
        OR f.BOOKING_COUNT IS DISTINCT FROM 1

    UNION ALL

    -- 9. Fact date relationship

    SELECT
        'BOOKINGS',
        'FACT_DATE_RELATIONSHIP',
        f.BOOKING_ID::VARCHAR,
        1,
        'Fact references an incorrect or missing calendar date'
    FROM {{ ref('fact_bookings') }} f
    LEFT JOIN {{ ref('dim_date') }} d
        ON f.DATE_KEY = d.DATE_KEY
    WHERE d.DATE_KEY IS NULL
        OR f.BOOKING_DATE::DATE IS DISTINCT FROM d.FULL_DATE

    UNION ALL

    {% for entity in fact_dimensions %}

        -- 10. Historical dimension resolution

        SELECT
            '{{ entity.name | upper }}',
            'HISTORICAL_DIMENSION_RESOLUTION',
            f.BOOKING_ID::VARCHAR,
            1,
            'Invalid historical or inferred dimension association'
        FROM {{ ref('fact_bookings') }} f
        LEFT JOIN {{ ref('dim_' ~ entity.name) }} d
            ON f.{{ entity.sk }} = d.DBT_SCD_ID
        LEFT JOIN (
            SELECT
                {{ entity.key }},
                DBT_SCD_ID,
                DBT_VALID_FROM
            FROM {{ ref('dim_' ~ entity.name) }}
            QUALIFY ROW_NUMBER() OVER (
                PARTITION BY {{ entity.key }}
                ORDER BY DBT_VALID_FROM, DBT_SCD_ID
            ) = 1
        ) e
            ON f.{{ entity.key }} = e.{{ entity.key }}
        WHERE f.{{ entity.status }} IS NULL
            OR f.{{ entity.status }} NOT IN (
                'HISTORICAL_MATCH',
                'INFERRED_MATCH',
                'UNKNOWN'
            )
            OR (
                f.{{ entity.status }} <> 'UNKNOWN'
                AND (
                    d.DBT_SCD_ID IS NULL
                    OR f.{{ entity.key }}
                        IS DISTINCT FROM d.{{ entity.key }}
                )
            )
            OR (
                f.{{ entity.status }} = 'UNKNOWN'
                AND f.{{ entity.sk }} IS NOT NULL
            )
            OR (
                f.{{ entity.status }} = 'HISTORICAL_MATCH'
                AND NOT COALESCE(
                    f.BOOKING_DATE >= d.DBT_VALID_FROM
                    AND f.BOOKING_DATE < d.DBT_VALID_TO,
                    FALSE
                )
            )
            OR (
                f.{{ entity.status }} = 'INFERRED_MATCH'
                AND NOT COALESCE(
                    (
                        f.BOOKING_DATE < e.DBT_VALID_FROM
                        AND f.{{ entity.sk }} = e.DBT_SCD_ID
                    )
                    {% if entity.name == 'hosts' %}
                        OR (
                            f.LISTING_MATCH_STATUS = 'INFERRED_MATCH'
                            AND f.BOOKING_DATE >= d.DBT_VALID_FROM
                            AND f.BOOKING_DATE < d.DBT_VALID_TO
                        )
                    {% endif %},
                    FALSE
                )
            )
            OR (
                f.{{ entity.status }} = 'UNKNOWN'
                AND (
                    EXISTS (
                        SELECT 1
                        FROM {{ ref('dim_' ~ entity.name) }} c
                        WHERE c.{{ entity.key }} = f.{{ entity.key }}
                            AND f.BOOKING_DATE >= c.DBT_VALID_FROM
                            AND f.BOOKING_DATE < c.DBT_VALID_TO
                    )
                    OR COALESCE(
                        f.BOOKING_DATE < e.DBT_VALID_FROM,
                        FALSE
                    )
                )
            )

        UNION ALL

    {% endfor %}

    -- 11. Listing to Host dimensional alignment

    SELECT
        'BOOKINGS',
        'LISTING_HOST_ALIGNMENT',
        f.BOOKING_ID::VARCHAR,
        1,
        'Fact host does not belong to the selected listing version'
    FROM {{ ref('fact_bookings') }} f
    INNER JOIN {{ ref('dim_listings') }} l
        ON f.LISTING_SK = l.DBT_SCD_ID
    WHERE f.HOST_ID IS DISTINCT FROM l.HOST_ID

    UNION ALL

    -- 12. Fact to OBT grain and financial reconciliation

    SELECT
        'BOOKINGS',
        'OBT_RECONCILIATION',
        COALESCE(
            f.BOOKING_ID::VARCHAR,
            o.BOOKING_ID::VARCHAR
        ),
        1,
        'OBT grain or financial measures differ from Fact'
    FROM (
        SELECT
            BOOKING_ID,
            COUNT(*) AS RECORD_COUNT,
            SUM(TOTAL_AMOUNT) AS TOTAL_AMOUNT,
            SUM(CLEANING_FEE) AS CLEANING_FEE,
            SUM(SERVICE_FEE) AS SERVICE_FEE,
            SUM(BOOKING_COUNT) AS BOOKING_COUNT
        FROM {{ ref('fact_bookings') }}
        GROUP BY BOOKING_ID
    ) f
    FULL OUTER JOIN (
        SELECT
            BOOKING_ID,
            COUNT(*) AS RECORD_COUNT,
            SUM(TOTAL_AMOUNT) AS TOTAL_AMOUNT,
            SUM(CLEANING_FEE) AS CLEANING_FEE,
            SUM(SERVICE_FEE) AS SERVICE_FEE,
            SUM(BOOKING_COUNT) AS BOOKING_COUNT
        FROM {{ ref('obt') }}
        GROUP BY BOOKING_ID
    ) o
        ON f.BOOKING_ID = o.BOOKING_ID
    WHERE f.BOOKING_ID IS NULL
        OR o.BOOKING_ID IS NULL
        OR f.RECORD_COUNT IS DISTINCT FROM 1
        OR o.RECORD_COUNT IS DISTINCT FROM 1
        OR f.TOTAL_AMOUNT IS DISTINCT FROM o.TOTAL_AMOUNT
        OR f.CLEANING_FEE IS DISTINCT FROM o.CLEANING_FEE
        OR f.SERVICE_FEE IS DISTINCT FROM o.SERVICE_FEE
        OR f.BOOKING_COUNT IS DISTINCT FROM o.BOOKING_COUNT

    UNION ALL

    -- 13. Verify OBT contains only current dimension attributes.

    SELECT
        'BOOKINGS',
        'OBT_CURRENT_DIMENSION_INTEGRITY',
        o.BOOKING_ID::VARCHAR,
        1,
        'Incorrect current dimension association'
    FROM {{ ref('obt') }} o
    LEFT JOIN {{ ref('dim_listings') }} l
        ON o.LISTING_ID = l.LISTING_ID
        AND l.DBT_VALID_TO::DATE = '9999-12-31'::DATE
    LEFT JOIN {{ ref('dim_hosts') }} h
        ON l.HOST_ID = h.HOST_ID
        AND h.DBT_VALID_TO::DATE = '9999-12-31'::DATE
    WHERE o.LISTING_SK IS DISTINCT FROM l.DBT_SCD_ID
        OR o.HOST_SK IS DISTINCT FROM h.DBT_SCD_ID
        OR o.HOST_ID IS DISTINCT FROM l.HOST_ID
        OR o.PROPERTY_TYPE IS DISTINCT FROM l.PROPERTY_TYPE
        OR o.ROOM_TYPE IS DISTINCT FROM l.ROOM_TYPE
        OR o.CITY IS DISTINCT FROM l.CITY
        OR o.COUNTRY IS DISTINCT FROM l.COUNTRY
        OR o.ACCOMMODATES IS DISTINCT FROM l.ACCOMMODATES
        OR o.BEDROOMS IS DISTINCT FROM l.BEDROOMS
        OR o.BATHROOMS IS DISTINCT FROM l.BATHROOMS
        OR o.TAG IS DISTINCT FROM l.TAG
        OR o.HOST_NAME IS DISTINCT FROM h.HOST_NAME
        OR o.HOST_SINCE IS DISTINCT FROM h.HOST_SINCE
        OR o.IS_SUPERHOST IS DISTINCT FROM h.IS_SUPERHOST
        OR o.RESPONSE_RATE IS DISTINCT FROM h.RESPONSE_RATE
        OR o.RESPONSE_RATE_QUALITY
            IS DISTINCT FROM h.RESPONSE_RATE_QUALITY
)
SELECT *
FROM violations