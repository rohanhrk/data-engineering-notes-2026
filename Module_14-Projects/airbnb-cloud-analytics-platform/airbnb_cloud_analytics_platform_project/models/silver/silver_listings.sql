{{
    config(
        materialized='incremental',
        schema='silver',
        unique_key='LISTING_ID',
        incremental_strategy='merge',
        post_hook="{{ remove_non_valid_records(ref('validate_listings'), 'LISTING_ID') }}"
    )
}}

SELECT
    LISTING_ID,
    HOST_ID,
    PROPERTY_TYPE,
    ROOM_TYPE,
    CITY,
    COUNTRY,
    ACCOMMODATES,
    BEDROOMS,
    BATHROOMS,
    {{ tag('PRICE_PER_NIGHT') }} AS TAG,
    CREATED_AT
FROM {{ ref('validate_listings') }}
WHERE DQ_STATUS = 'VALID'