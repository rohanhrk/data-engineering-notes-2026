{{ config(
    materialized='view',
    schema='serving'
) }}

{% set TABLES_CONFIGS = [
    {
        "table": "fact_bookings",
        "alias": "booking",
        "columns": [
            "booking_id",
            "listing_id",
            "date_key",
            "booking_date",
            "booking_status",
            "total_amount",
            "cleaning_fee",
            "service_fee",
            "booking_count",
            {"name": "created_at", "alias": "booking_created_at"},
            "dw_loaded_at"
        ]
    },
    {
        "table": "dim_listings",
        "alias": "listing",
        "columns": [
            {"name": "dbt_scd_id", "alias": "listing_sk"},
            "host_id",
            "property_type",
            "room_type",
            "city",
            "country",
            "accommodates",
            "bedrooms",
            "bathrooms",
            "tag",
            "listing_created_at"
        ],
        "join_type": "LEFT JOIN",
        "joining_condition": "
            booking.listing_id = listing.listing_id
            AND listing.dbt_valid_to::DATE = '9999-12-31'::DATE
        "
    },
    {
        "table": "dim_hosts",
        "alias": "host",
        "columns": [
            {"name": "dbt_scd_id", "alias": "host_sk"},
            "host_name",
            "host_since",
            "is_superhost",
            "response_rate",
            "response_rate_quality",
            "host_created_at"
        ],
        "join_type": "LEFT JOIN",
        "joining_condition": "
            listing.host_id = host.host_id
            AND host.dbt_valid_to::DATE = '9999-12-31'::DATE
        "
    },
    {
        "table": "dim_date",
        "alias": "calendar",
        "columns": [
            "full_date",
            "day_of_month",
            "day_name",
            "day_of_week",
            "week_of_year",
            "iso_week_year",
            "month_number",
            "month_name",
            "quarter",
            "year",
            "is_weekend"
        ],
        "join_type": "LEFT JOIN",
        "joining_condition": "
            booking.date_key = calendar.date_key
        "
    }
] %}

{{ generate_obt(TABLES_CONFIGS) }}