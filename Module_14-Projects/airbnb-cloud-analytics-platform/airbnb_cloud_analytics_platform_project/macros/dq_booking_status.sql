{% test dq_booking_status(model, column_name) %}
    SELECT *
    FROM {{ model }}
    WHERE {{ column_name }} IS NULL
        OR LOWER(TRIM({{ column_name }})) NOT IN (
            'confirmed',
            'cancelled',
            'pending'
        )

{% endtest %}