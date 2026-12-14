{{
    config(
        materialized = 'ephemeral',
    )
}}

WITH bookings AS (
    SELECT
        BOOKING_ID,
        LISTING_ID,
        BOOKING_DATE,
        BOOKING_STATUS,
        CREATED_AT AS BOOKING_CREATED_AT
    FROM {{ ref('silver_bookings') }}
)

SELECT *
FROM bookings