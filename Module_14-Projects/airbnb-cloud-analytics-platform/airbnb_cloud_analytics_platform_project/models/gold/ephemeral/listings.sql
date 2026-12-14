{{
    config(
        materialized='ephemeral'
    )
}}

SELECT
    LISTING_ID,
    HOST_ID,
    PROPERTY_TYPE,
    ROOM_TYPE,
    CITY,
    COUNTRY,
    ACCOMMODATES AS ACCOMMODATES,
    BEDROOMS,
    BATHROOMS,
    TAG,
    CREATED_AT AS LISTING_CREATED_AT
FROM {{ ref('silver_listings') }}