# Tableau / Power BI integration
Use the native Snowflake connector, the AIRBNB_BI_READER role, a BI warehouse and the production database. Select SERVING.MARKET_MONTHLY, HOST_MONTHLY, LISTING_MONTHLY and BOOKING_DETAIL. Do not join aggregate marts to one another: they have different grains. Use independent report pages. MONITORING.DQ_RUN_SUMMARY and DQ_LATEST_FAILURES are the quality report sources.

Power BI: Get Data > Snowflake > supply server and warehouse > authenticate > select views. Import for a small portfolio dataset, DirectQuery if required for freshness. In Tableau, Connect > Snowflake > sign in > select database/schema and views. Configure refresh in the BI platform only if desired; none is provisioned here.

## Power BI measures (table named Market)
```dax
Bookings = SUM(Market[BOOKING_COUNT])
Confirmed Gross Value = SUM(Market[CONFIRMED_GROSS_VALUE])
Cancellation Rate = DIVIDE(SUM(Market[CANCELLED_COUNT]), SUM(Market[BOOKING_COUNT]))
ADR = DIVIDE(SUM(Market[CONFIRMED_ROOM_VALUE]), SUM(Market[CONFIRMED_NIGHTS]))
```
Tableau equivalents use SUM numerator / SUM denominator with zero guards. Display cancellation rate as percent. Never average precomputed rates across groups. Suggested pages: executive KPIs + monthly trend + country/city breakdown; host performance; listing performance; data quality history. Booking date is not stay/check-in date. No occupancy or realized revenue claim is supported by these sources. No PBIX/TWB is included; connector and measures require manual setup.
