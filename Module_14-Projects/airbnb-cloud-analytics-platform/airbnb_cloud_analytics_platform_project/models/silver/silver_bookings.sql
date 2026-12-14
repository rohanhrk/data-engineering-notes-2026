{{
    config(
        materialized='incremental',
        schema='silver',
        unique_key='BOOKING_ID',
        incremental_strategy='merge',
        post_hook="{{ remove_non_valid_records(ref('validate_bookings'), 'BOOKING_ID') }}"
    )
}}

SELECT
    BOOKING_ID,
    LISTING_ID,
    BOOKING_DATE,
    LOWER(TRIM(BOOKING_STATUS)) AS BOOKING_STATUS,
    NIGHTS_BOOKED,
    BOOKING_AMOUNT,
    {{ multiply('NIGHTS_BOOKED', 'BOOKING_AMOUNT', 2) }}
        AS TOTAL_AMOUNT,
    CLEANING_FEE,
    SERVICE_FEE,
    CREATED_AT
FROM {{ ref('validate_bookings') }}
WHERE DQ_STATUS = 'VALID'