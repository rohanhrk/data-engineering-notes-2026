{% macro generate_obt(tables_configs) %}
    SELECT
        {% for config in tables_configs %}
            {% set outer_last_loop = loop.last %}
            {% for column in config["columns"] %}
                {% set inner_last_loop = loop.last %}
                {% if column is mapping %}
                    {{ config["alias"] }}.{{ column["name"] }}
                    AS {{ column["alias"] }}
                {% else %}
                    {{ config["alias"] }}.{{ column }}
                {% endif %}
                {{ "," if not (
                    outer_last_loop and inner_last_loop
                ) }}
            {% endfor %}
        {% endfor %}
    FROM
        {% for config in tables_configs %}
            {% if loop.first %}
                {{ ref(config["table"]) }} AS {{ config["alias"] }}
            {% else %}
                {{ config.get("join_type", "LEFT JOIN") }}
                {{ ref(config["table"]) }} AS {{ config["alias"] }}
                ON {{ config["joining_condition"] }}
            {% endif %}
        {% endfor %}
{% endmacro %}