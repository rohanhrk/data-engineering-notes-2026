{% set nights_booked = 2 %}

SELECT * FROM {{ref('bronze_bookings')}}
WHERE nights_booked > {{ nights_booked }}