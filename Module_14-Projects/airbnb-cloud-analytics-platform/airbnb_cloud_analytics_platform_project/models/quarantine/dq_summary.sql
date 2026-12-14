{{
    config(
        materialized="view",
        schema="quarantine",
        tags=["data_quality", "quarantine", "monitoring"]
    )
}}

-- ==================================================
-- DATA QUALITY RECORD SUMMARY
-- Purpose: Monitor record-level validation results
-- Grain: One record per entity per DQ status
-- ==================================================
{% set entities = [
    'hosts',
    'listings',
    'bookings'
] %}

WITH record_counts AS (
    {% for entity in entities %}
        SELECT
            UPPER('{{ entity }}') AS ENTITY,
            DQ_STATUS,
            COUNT(*) AS RECORD_COUNT
        FROM {{ ref('validate_' ~ entity) }}
        GROUP BY DQ_STATUS

        {% if not loop.last %}
            UNION ALL
        {% endif %}
    {% endfor %}
),

entities AS (
    SELECT COLUMN1 AS ENTITY
    FROM VALUES
        {% for entity in entities %}
            ('{{ entity | upper }}')
            {% if not loop.last %}, {% endif %}
        {% endfor %}
),

statuses AS (
    SELECT COLUMN1 AS DQ_STATUS
    FROM VALUES
        ('VALID'),
        ('REJECTED'),
        ('SUPERSEDED')
),

expected_combinations AS (
    SELECT
        e.ENTITY,
        s.DQ_STATUS
    FROM entities e
    CROSS JOIN statuses s
)

SELECT
    e.ENTITY,
    e.DQ_STATUS,
    COALESCE(r.RECORD_COUNT, 0) AS RECORD_COUNT
FROM expected_combinations e
LEFT JOIN record_counts r
    ON e.ENTITY = r.ENTITY
    AND e.DQ_STATUS = r.DQ_STATUS