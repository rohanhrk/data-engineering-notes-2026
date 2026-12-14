{% set flag = False %}

SELECT * FROM {{ ref('bronze_bookings') }}
{% if flag == True %}
WHERE nights_booked > 2
{% else %}
WHERE nights_booked = 1
{% endif %}