{{
    config(
        materialized='incremental',
        schema='silver',
        unique_key='HOST_ID',
        incremental_strategy='merge',
        post_hook="{{ remove_non_valid_records(ref('validate_hosts'), 'HOST_ID') }}"
    )
}}

SELECT
    HOST_ID,
    REPLACE(HOST_NAME, ' ', '_') AS HOST_NAME,
    HOST_SINCE,
    IS_SUPERHOST,
    RESPONSE_RATE,
    CASE
        WHEN RESPONSE_RATE > 95 THEN 'VERY GOOD'
        WHEN RESPONSE_RATE > 80 THEN 'GOOD'
        WHEN RESPONSE_RATE > 60 THEN 'FAIR'
        ELSE 'POOR'
    END AS RESPONSE_RATE_QUALITY,
    CREATED_AT
FROM {{ ref('validate_hosts') }}
WHERE DQ_STATUS = 'VALID'