{{
    config(
        materialized='incremental',
        schema='bronze',
        incremental_strategy='append'
    )
}}

{{ append_ingested_records(source('staging', 'listings')) }}