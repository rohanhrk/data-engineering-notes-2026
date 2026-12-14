{% macro remove_non_valid_records(validation_relation, business_key) %}

    DELETE FROM {{ this }}
    WHERE NOT EXISTS (
        SELECT 1
        FROM {{ validation_relation }} v
        WHERE v.{{ business_key }} = {{ this }}.{{ business_key }}
            AND v.DQ_STATUS = 'VALID'
    )

{% endmacro %}