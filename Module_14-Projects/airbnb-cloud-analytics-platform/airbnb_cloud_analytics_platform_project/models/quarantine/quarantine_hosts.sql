{{
    config(
        materialized="table",
        schema="quarantine",
        tags=["data_quality", "quarantine"]
    )
}}

-- ==================================================
-- QUARANTINE HOSTS
-- Purpose: Store rejected host records
-- Grain: One record per rejected Bronze record
-- ==================================================
SELECT *
FROM {{ ref('validate_hosts') }}
WHERE DQ_STATUS = 'REJECTED'