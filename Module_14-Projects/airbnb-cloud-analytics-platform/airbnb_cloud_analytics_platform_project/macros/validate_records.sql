{% macro validate_records(
    source_relation,
    key,
    rules,
    parent_relation=none,
    parent_key=none,
    version_column='CREATED_AT'
) %}

    WITH ranked AS (
        {{ rank_source_versions(
            source_relation=source_relation,
            key=key,
            version_column=version_column
        ) }}
    ),

    checked AS (
        SELECT
            b.*,
            ARRAY_CONSTRUCT_COMPACT(
                IFF(
                    b.{{ key }} IS NULL,
                    'MISSING_BUSINESS_KEY',
                    NULL
                ),
                IFF(
                    b.{{ version_column }} IS NULL,
                    'MISSING_CREATED_AT',
                    NULL
                ),
                IFF(
                    b.DQ_VERSION_RANK = 1
                    AND b.DQ_VERSION_COUNT > 1,
                    'AMBIGUOUS_LATEST_VERSION',
                    NULL
                )
                {% for rule in rules %}
                    , IFF(
                        {{ rule['condition'] }},
                        '{{ rule["reason"] }}',
                        NULL
                    )
                {% endfor %}
                {% if parent_relation is not none %}
                    , IFF(
                        b.{{ parent_key }} IS NOT NULL
                        AND p.{{ parent_key }} IS NULL,
                        'MISSING_VALID_PARENT',
                        NULL
                    )
                {% endif %}
            ) AS DQ_FAILURE_REASONS
        FROM ranked b
        {% if parent_relation is not none %}
            LEFT JOIN {{ parent_relation }} p
                ON b.{{ parent_key }} = p.{{ parent_key }}
        {% endif %}
    )

    SELECT
        *,
        CASE
            WHEN {{ key }} IS NULL
                OR {{ version_column }} IS NULL
                THEN 'REJECTED'

            WHEN DQ_VERSION_RANK > 1
                THEN 'SUPERSEDED'

            WHEN DQ_VERSION_COUNT > 1
                THEN 'REJECTED'

            WHEN ARRAY_SIZE(DQ_FAILURE_REASONS) > 0
                THEN 'REJECTED'

            WHEN DQ_DUPLICATE_RANK > 1
                THEN 'SUPERSEDED'

            ELSE 'VALID'
        END AS DQ_STATUS,
        CURRENT_TIMESTAMP() AS DQ_VALIDATED_AT
    FROM checked

{% endmacro %}