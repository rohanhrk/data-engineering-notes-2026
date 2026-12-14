{{
    config(
        materialized="view",
        schema="quarantine",
        tags=["data_quality", "quarantine", "monitoring"]
    )
}}

-- ==================================================
-- DATA QUALITY FAILURE SUMMARY
-- Purpose: Aggregate rejected records by failure reason
-- Grain: One record per entity per failure reason
-- ==================================================
{% set entities = [
    'hosts',
    'listings',
    'bookings'
] %}

{% for entity in entities %}
    SELECT
        UPPER('{{ entity }}') AS ENTITY,
        f.VALUE::VARCHAR AS FAILURE_REASON,
        COUNT(*) AS RECORD_COUNT
    FROM {{ ref('quarantine_' ~ entity) }} q,
    LATERAL FLATTEN(
        INPUT => q.DQ_FAILURE_REASONS
    ) f
    GROUP BY
        f.VALUE::VARCHAR

    {% if not loop.last %}
        UNION ALL
    {% endif %}
{% endfor %}