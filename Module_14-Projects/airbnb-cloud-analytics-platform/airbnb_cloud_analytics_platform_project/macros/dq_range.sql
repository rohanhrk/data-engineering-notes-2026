{% test dq_range(
    model,
    column_name,
    minimum=none,
    maximum=none
) %}

    SELECT *
    FROM {{ model }}
    WHERE (
        1 = 0
        {% if minimum is not none %}
            OR {{ column_name }} < {{ minimum }}
        {% endif %}
        {% if maximum is not none %}
            OR {{ column_name }} > {{ maximum }}
        {% endif %}
    )

{% endtest %}