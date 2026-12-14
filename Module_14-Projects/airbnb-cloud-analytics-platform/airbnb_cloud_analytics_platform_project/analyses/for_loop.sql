{% set cols = ["listing_id", "nights_booked", "booking_status"] %}

SELECT
    {% for col in cols %}
        {{col}} {% if not loop.last %},{% endif %}
    {% endfor %}
FROM {{ ref('bronze_bookings') }}