
{{
    config(
        materialized="table",
        schema="validation"
    )
}}


-- ==================================================
-- LISTING DATA QUALITY RULES
-- ==================================================

{% set rules = [

    {
        "condition":
            "b.listing_id <= 0",

        "reason": "INVALID_LISTING_ID"
    },

    {
        "condition":
            "b.host_id IS NULL",

        "reason": "MISSING_HOST_ID"
    },

    {
        "condition":
            "b.host_id <= 0",

        "reason": "INVALID_HOST_ID"
    },

    {
        "condition":
            "b.property_type IS NULL
             OR TRIM(b.property_type) = ''",

        "reason": "MISSING_PROPERTY_TYPE"
    },

    {
        "condition":
            "b.room_type IS NULL
             OR TRIM(b.room_type) = ''",

        "reason": "MISSING_ROOM_TYPE"
    },

    {
        "condition":
            "b.city IS NULL
             OR TRIM(b.city) = ''",

        "reason": "MISSING_CITY"
    },

    {
        "condition":
            "b.country IS NULL
             OR TRIM(b.country) = ''",

        "reason": "MISSING_COUNTRY"
    },

    {
        "condition":
            "b.accommodates IS NULL",

        "reason": "MISSING_CAPACITY"
    },

    {
        "condition":
            "b.accommodates < 1",

        "reason": "INVALID_CAPACITY"
    },

    {
        "condition":
            "b.bedrooms IS NULL",

        "reason": "MISSING_BEDROOMS"
    },

    {
        "condition":
            "b.bedrooms < 0",

        "reason": "INVALID_BEDROOMS"
    },

    {
        "condition":
            "b.bathrooms IS NULL",

        "reason": "MISSING_BATHROOMS"
    },

    {
        "condition":
            "b.bathrooms < 0",

        "reason": "INVALID_BATHROOMS"
    },

    {
        "condition":
            "b.price_per_night IS NULL",

        "reason": "MISSING_PRICE"
    },

    {
        "condition":
            "b.price_per_night <= 0",

        "reason": "INVALID_PRICE"
    }

] %}


-- ==================================================
-- EXECUTE METADATA-DRIVEN VALIDATION
-- ==================================================

{% set valid_hosts %}
    (
        SELECT HOST_ID
        FROM {{ ref('validate_hosts') }}
        WHERE DQ_STATUS = 'VALID'
    )
{% endset %}

{{ validate_records(
    source_relation=ref('bronze_listings'),
    key='LISTING_ID',
    rules=rules,
    parent_relation=valid_hosts,
    parent_key='HOST_ID'
) }}