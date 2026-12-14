
{{
    config(
        materialized="table",
        schema="validation"
    )
}}


-- ==================================================
-- BOOKING DATA QUALITY RULES
-- ==================================================

{% set rules = [

    {
        "condition":
            "b.listing_id IS NULL",

        "reason": "MISSING_LISTING_ID"
    },

    {
        "condition":
            "b.booking_date IS NULL",

        "reason": "MISSING_BOOKING_DATE"
    },

    {
        "condition":
            "b.booking_date::date < '2000-01-01'::date",

        "reason": "INVALID_HISTORICAL_BOOKING_DATE"
    },

    {
        "condition":
            "b.booking_date::date > CURRENT_DATE()",

        "reason": "FUTURE_BOOKING_DATE"
    },

    {
        "condition":
            "b.nights_booked IS NULL
             OR b.nights_booked < 1",

        "reason": "INVALID_NIGHTS"
    },

    {
        "condition":
            "b.booking_amount IS NULL
             OR b.booking_amount <= 0",

        "reason": "INVALID_BOOKING_AMOUNT"
    },

    {
        "condition":
            "b.cleaning_fee IS NULL
             OR b.cleaning_fee < 0",

        "reason": "INVALID_CLEANING_FEE"
    },

    {
        "condition":
            "b.service_fee IS NULL
             OR b.service_fee < 0",

        "reason": "INVALID_SERVICE_FEE"
    },

    {
        'condition': 'b.BOOKING_STATUS IS NULL',
        'reason': 'MISSING_BOOKING_STATUS'
    },

    {
        "condition":
            "b.booking_status IS NULL
             OR LOWER(TRIM(b.booking_status)) NOT IN (
                 'confirmed',
                 'cancelled',
                 'pending'
             )",

        "reason": "INVALID_BOOKING_STATUS"
    }

] %}


-- ==================================================
-- EXECUTE METADATA-DRIVEN VALIDATION
-- ==================================================

{% set valid_listings %}
    (
        SELECT LISTING_ID
        FROM {{ ref('validate_listings') }}
        WHERE DQ_STATUS = 'VALID'
    )
{% endset %}

{{ validate_records(
    source_relation=ref('bronze_bookings'),
    key='BOOKING_ID',
    rules=rules,
    parent_relation=valid_listings,
    parent_key='LISTING_ID'
) }}
