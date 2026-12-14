{% macro rank_source_versions(
    source_relation,
    key,
    version_column='CREATED_AT'
) %}

    {% set payload_columns = [] %}

    {% if execute %}
        {% for column in adapter.get_columns_in_relation(source_relation) %}
            {% if column.name | upper not in [
                'INGESTED_AT',
                'DW_LOADED_AT'
            ] %}
                {% do payload_columns.append(
                    adapter.quote(column.name)
                ) %}
            {% endif %}
        {% endfor %}
    {% endif %}

    WITH duplicate_ranked AS (
        SELECT
            *,
            ROW_NUMBER() OVER (
                PARTITION BY
                    {% if payload_columns | length > 0 %}
                        {{ payload_columns | join(', ') }}
                    {% else %}
                        {{ key }}, {{ version_column }}
                    {% endif %}
                ORDER BY INGESTED_AT ASC NULLS LAST
            ) AS DQ_DUPLICATE_RANK
        FROM {{ source_relation }}
    ),
    version_ranked AS (
        SELECT
            *,
            DENSE_RANK() OVER (
                PARTITION BY {{ key }}
                ORDER BY {{ version_column }} DESC NULLS LAST
            ) AS DQ_VERSION_RANK,
            COUNT_IF(
                DQ_DUPLICATE_RANK = 1
            ) OVER (
                PARTITION BY {{ key }}, {{ version_column }}
            ) AS DQ_VERSION_COUNT
        FROM duplicate_ranked
    )
    SELECT *
    FROM version_ranked

{% endmacro %}