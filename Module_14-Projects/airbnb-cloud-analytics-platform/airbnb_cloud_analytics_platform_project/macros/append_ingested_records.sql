{% macro append_ingested_records(source_relation) %}

    SELECT *
    FROM {{ source_relation }}

    {% if is_incremental() %}
        WHERE INGESTED_AT > (
            SELECT COALESCE(
                MAX(INGESTED_AT),
                '1900-01-01'::TIMESTAMP_LTZ
            )
            FROM {{ this }}
        )
    {% endif %}

{% endmacro %}