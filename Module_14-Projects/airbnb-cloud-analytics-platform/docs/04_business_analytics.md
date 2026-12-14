# Business Analytics and Sample SQL Queries

[Back to README](../README.md)

## 1. Overview

The Gold layer provides analytics-ready datasets for business stakeholders, analysts and reporting applications.

The platform supports financial analysis, booking demand analysis, host performance, listing performance, concentration analysis and financial reconciliation.

## 2. Analytical Serving Models

| Dataset | Business Purpose |
|---|---|
| FACT_BOOKINGS | Booking volume and financial analysis |
| DIM_DATE | Calendar-based reporting |
| DIM_HOSTS | Host attributes and historical segmentation |
| DIM_LISTINGS | Listing attributes and historical segmentation |
| DIM_BOOKINGS | Historical booking changes |
| OBT | Denormalized self-service reporting |

## 3. Query Configuration

```sql
USE WAREHOUSE AIRBNB_DEV_WH;
USE DATABASE AIRBNB_DEV_DB;
USE SCHEMA GOLD;
```

Adjust the database and warehouse according to the deployment.

Resolve the physical schema locations of snapshot dimensions before executing dimension joins.

The following queries analyze accepted booking records.

Financial aggregations assume a consistent currency. Apply appropriate booking status filters when a business metric requires a specific eligible population.

## 4. Business Metrics Catalog

| Metric | Definition |
|---|---|
| Total Bookings | SUM(BOOKING_COUNT) |
| Gross Booking Value | SUM(TOTAL_AMOUNT) |
| Platform Fees | SUM(SERVICE_FEE) |
| Average Booking Value | GBV / Total Bookings |
| Fee per Booking | Platform Fees / Total Bookings |
| Effective Take Rate | Platform Fees / GBV * 100 |
| Booking Growth | Percentage change in booking volume |
| Fee Growth | Percentage change in platform fees |
| Active Hosts | Distinct hosts with recorded bookings |
| Booked Listings | Distinct listings with recorded bookings |
| Host Concentration | Top host GBV / Matched host GBV |
| Host HHI | Sum of squared host GBV percentage shares |
| Demand Anomaly Score | Historical daily booking Z-score |
| Financial Leakage | Potential undercharging against expected fees |

## 5. Executive Business KPI Summary

Business question: What is the overall booking and financial performance?

```sql
SELECT
    SUM(BOOKING_COUNT) AS TOTAL_BOOKINGS,
    SUM(TOTAL_AMOUNT) AS GROSS_BOOKING_VALUE,
    SUM(SERVICE_FEE) AS PLATFORM_FEES,
    ROUND(
        SUM(TOTAL_AMOUNT)
        / NULLIF(SUM(BOOKING_COUNT), 0),
        2
    ) AS AVG_BOOKING_VALUE,
    ROUND(
        SUM(SERVICE_FEE)
        / NULLIF(SUM(BOOKING_COUNT), 0),
        2
    ) AS AVG_FEE_PER_BOOKING,
    ROUND(
        100.0 * SUM(SERVICE_FEE)
        / NULLIF(SUM(TOTAL_AMOUNT), 0),
        2
    ) AS EFFECTIVE_TAKE_RATE_PCT
FROM FACT_BOOKINGS;
```

Business applications:

- Executive reporting.
- Platform financial performance.
- Monetization analysis.

## 6. Monthly Booking and Financial Trends

Business question: How does business performance change over time?

```sql
SELECT
    DATE_TRUNC('MONTH', BOOKING_DATE)::DATE
        AS BUSINESS_MONTH,
    SUM(BOOKING_COUNT) AS TOTAL_BOOKINGS,
    SUM(TOTAL_AMOUNT) AS GROSS_BOOKING_VALUE,
    SUM(SERVICE_FEE) AS PLATFORM_FEES,
    ROUND(
        SUM(TOTAL_AMOUNT)
        / NULLIF(SUM(BOOKING_COUNT), 0),
        2
    ) AS AVG_BOOKING_VALUE
FROM FACT_BOOKINGS
GROUP BY BUSINESS_MONTH
ORDER BY BUSINESS_MONTH;
```

Business applications:

- Monthly performance reviews.
- Seasonal demand analysis.
- Financial trend reporting.

## 7. Month-over-Month Growth

Business question: Is booking demand and platform fee contribution increasing or declining?

```sql
WITH MONTHLY_METRICS AS (
    SELECT
        DATE_TRUNC('MONTH', BOOKING_DATE)::DATE
            AS BUSINESS_MONTH,
        SUM(BOOKING_COUNT) AS TOTAL_BOOKINGS,
        SUM(SERVICE_FEE) AS PLATFORM_FEES
    FROM FACT_BOOKINGS
    GROUP BY BUSINESS_MONTH
),
MONTHLY_COMPARISON AS (
    SELECT
        *,
        LAG(BUSINESS_MONTH) OVER (
            ORDER BY BUSINESS_MONTH
        ) AS PREVIOUS_MONTH,
        LAG(TOTAL_BOOKINGS) OVER (
            ORDER BY BUSINESS_MONTH
        ) AS PREVIOUS_BOOKINGS,
        LAG(PLATFORM_FEES) OVER (
            ORDER BY BUSINESS_MONTH
        ) AS PREVIOUS_FEES
    FROM MONTHLY_METRICS
)
SELECT
    BUSINESS_MONTH,
    TOTAL_BOOKINGS,
    PLATFORM_FEES,
    CASE
        WHEN DATEDIFF(
            'MONTH', PREVIOUS_MONTH, BUSINESS_MONTH
        ) = 1 THEN ROUND(
            100.0 * (
                TOTAL_BOOKINGS - PREVIOUS_BOOKINGS
            ) / NULLIF(PREVIOUS_BOOKINGS, 0),
            2
        )
    END AS BOOKING_GROWTH_PCT,
    CASE
        WHEN DATEDIFF(
            'MONTH', PREVIOUS_MONTH, BUSINESS_MONTH
        ) = 1 THEN ROUND(
            100.0 * (
                PLATFORM_FEES - PREVIOUS_FEES
            ) / NULLIF(PREVIOUS_FEES, 0),
            2
        )
    END AS FEE_GROWTH_PCT
FROM MONTHLY_COMPARISON
ORDER BY BUSINESS_MONTH;
```

Use completed reporting months for meaningful comparisons.

SQL concepts: CTEs, LAG, window functions and division-by-zero handling.

## 8. Rolling 7-Day and 30-Day Performance

Business question: What is the underlying demand trend after reducing daily fluctuations?

```sql
WITH DAILY_METRICS AS (
    SELECT
        BOOKING_DATE::DATE AS BUSINESS_DATE,
        SUM(BOOKING_COUNT) AS TOTAL_BOOKINGS,
        SUM(SERVICE_FEE) AS PLATFORM_FEES
    FROM FACT_BOOKINGS
    GROUP BY BUSINESS_DATE
),
DATE_SPINE AS (
    SELECT
        D.FULL_DATE AS BUSINESS_DATE,
        COALESCE(M.TOTAL_BOOKINGS, 0) AS TOTAL_BOOKINGS,
        COALESCE(M.PLATFORM_FEES, 0) AS PLATFORM_FEES
    FROM DIM_DATE D
    LEFT JOIN DAILY_METRICS M
        ON D.FULL_DATE = M.BUSINESS_DATE
    WHERE D.FULL_DATE BETWEEN
        (SELECT MIN(BUSINESS_DATE) FROM DAILY_METRICS)
        AND
        (SELECT MAX(BUSINESS_DATE) FROM DAILY_METRICS)
),
ROLLING_METRICS AS (
    SELECT
        *,
        SUM(TOTAL_BOOKINGS) OVER (
            ORDER BY BUSINESS_DATE
            ROWS BETWEEN 6 PRECEDING AND CURRENT ROW
        ) AS BOOKINGS_7D,
        SUM(TOTAL_BOOKINGS) OVER (
            ORDER BY BUSINESS_DATE
            ROWS BETWEEN 29 PRECEDING AND CURRENT ROW
        ) AS BOOKINGS_30D,
        SUM(PLATFORM_FEES) OVER (
            ORDER BY BUSINESS_DATE
            ROWS BETWEEN 29 PRECEDING AND CURRENT ROW
        ) AS PLATFORM_FEES_30D,
        COUNT(*) OVER (
            ORDER BY BUSINESS_DATE
            ROWS BETWEEN 29 PRECEDING AND CURRENT ROW
        ) AS WINDOW_DAYS
    FROM DATE_SPINE
)
SELECT *
FROM ROLLING_METRICS
WHERE WINDOW_DAYS = 30
ORDER BY BUSINESS_DATE;
```

The date spine ensures that window frames represent calendar days rather than only dates containing bookings.

Missing dates should represent zero business activity only when ingestion completeness is established.

## 9. Top Performing Hosts

Business question: Which hosts contribute the highest booking value?

```sql
WITH HOST_PERFORMANCE AS (
    SELECT
        H.HOST_ID,
        SUM(F.BOOKING_COUNT) AS TOTAL_BOOKINGS,
        SUM(F.TOTAL_AMOUNT) AS GROSS_BOOKING_VALUE,
        SUM(F.SERVICE_FEE) AS PLATFORM_FEES
    FROM FACT_BOOKINGS F
    INNER JOIN DIM_HOSTS H
        ON F.HOST_SK = H.DBT_SCD_ID
    GROUP BY H.HOST_ID
)
SELECT
    *,
    DENSE_RANK() OVER (
        ORDER BY GROSS_BOOKING_VALUE DESC
    ) AS HOST_RANK
FROM HOST_PERFORMANCE
ORDER BY GROSS_BOOKING_VALUE DESC, HOST_ID
LIMIT 10;
```

Historical host versions are consolidated by HOST_ID.

Unmatched fact records are excluded by the inner join and should be evaluated through dimension coverage monitoring.

## 10. Top Performing Listings

Business question: Which listings contribute the highest booking value?

```sql
WITH LISTING_PERFORMANCE AS (
    SELECT
        L.LISTING_ID,
        SUM(F.BOOKING_COUNT) AS TOTAL_BOOKINGS,
        SUM(F.TOTAL_AMOUNT) AS GROSS_BOOKING_VALUE,
        SUM(F.SERVICE_FEE) AS PLATFORM_FEES
    FROM FACT_BOOKINGS F
    INNER JOIN DIM_LISTINGS L
        ON F.LISTING_SK = L.DBT_SCD_ID
    GROUP BY L.LISTING_ID
)
SELECT
    *,
    ROUND(
        GROSS_BOOKING_VALUE
        / NULLIF(TOTAL_BOOKINGS, 0),
        2
    ) AS AVG_BOOKING_VALUE,
    DENSE_RANK() OVER (
        ORDER BY GROSS_BOOKING_VALUE DESC
    ) AS LISTING_RANK
FROM LISTING_PERFORMANCE
ORDER BY GROSS_BOOKING_VALUE DESC, LISTING_ID
LIMIT 10;
```

Business applications:

- Listing performance benchmarking.
- Identification of high-value properties.
- Listing engagement analysis.

## 11. Host Concentration Risk

Business question: Is the business dependent on a small number of hosts?

```sql
WITH HOST_METRICS AS (
    SELECT
        H.HOST_ID,
        SUM(F.TOTAL_AMOUNT) AS HOST_GBV
    FROM FACT_BOOKINGS F
    INNER JOIN DIM_HOSTS H
        ON F.HOST_SK = H.DBT_SCD_ID
    GROUP BY H.HOST_ID
),
HOST_SHARES AS (
    SELECT
        *,
        100.0 * HOST_GBV
        / NULLIF(SUM(HOST_GBV) OVER (), 0)
            AS GBV_SHARE_PCT,
        ROW_NUMBER() OVER (
            ORDER BY HOST_GBV DESC, HOST_ID
        ) AS HOST_RANK
    FROM HOST_METRICS
)
SELECT
    COUNT(*) AS ACTIVE_HOSTS,
    ROUND(
        MAX(GBV_SHARE_PCT),
        2
    ) AS TOP_HOST_CONTRIBUTION_PCT,
    ROUND(
        SUM(
            CASE
                WHEN HOST_RANK <= 10
                    THEN GBV_SHARE_PCT
                ELSE 0
            END
        ),
        2
    ) AS TOP_10_HOST_CONTRIBUTION_PCT,
    ROUND(
        SUM(POWER(GBV_SHARE_PCT, 2)),
        2
    ) AS HOST_CONCENTRATION_HHI
FROM HOST_SHARES;
```

The Herfindahl-Hirschman Index measures concentration using squared percentage shares.

A higher HHI indicates greater dependency on fewer hosts.

The denominator represents booking value associated with matched host dimensions. Concentration calculations assume non-negative booking contributions and a positive total.

## 12. ABC Listing Segmentation

Business question: Which listings contribute the majority of booking value?

```sql
WITH LISTING_METRICS AS (
    SELECT
        L.LISTING_ID,
        SUM(F.TOTAL_AMOUNT) AS LISTING_GBV
    FROM FACT_BOOKINGS F
    INNER JOIN DIM_LISTINGS L
        ON F.LISTING_SK = L.DBT_SCD_ID
    GROUP BY L.LISTING_ID
),
CONTRIBUTION AS (
    SELECT
        *,
        SUM(LISTING_GBV) OVER () AS TOTAL_GBV,
        SUM(LISTING_GBV) OVER (
            ORDER BY LISTING_GBV DESC, LISTING_ID
            ROWS BETWEEN UNBOUNDED PRECEDING
                AND CURRENT ROW
        ) AS CUMULATIVE_GBV
    FROM LISTING_METRICS
),
SEGMENTATION AS (
    SELECT
        *,
        100.0 * (
            CUMULATIVE_GBV - LISTING_GBV
        ) / NULLIF(TOTAL_GBV, 0)
            AS PRIOR_SHARE_PCT
    FROM CONTRIBUTION
)
SELECT
    LISTING_ID,
    LISTING_GBV,
    ROUND(
        100.0 * CUMULATIVE_GBV
        / NULLIF(TOTAL_GBV, 0),
        2
    ) AS CUMULATIVE_SHARE_PCT,
    CASE
        WHEN PRIOR_SHARE_PCT IS NULL
            THEN 'UNCLASSIFIED'
        WHEN PRIOR_SHARE_PCT < 80
            THEN 'A - HIGH VALUE'
        WHEN PRIOR_SHARE_PCT < 95
            THEN 'B - MEDIUM VALUE'
        ELSE 'C - LONG TAIL'
    END AS LISTING_SEGMENT
FROM SEGMENTATION
ORDER BY LISTING_GBV DESC, LISTING_ID;
```

The illustrative segmentation policy assigns listings contributing approximately the first 80% of booking value to segment A, the next 15% to segment B and the remainder to segment C.

Boundary-crossing listings remain in the preceding segment.

## 13. Statistical Demand Anomaly Detection

Business question: Is current booking demand unusually high or low compared with historical activity?

The Z-score compares daily booking volume against the previous 30 calendar days.

```sql
WITH DAILY_BOOKINGS AS (
    SELECT
        BOOKING_DATE::DATE AS BUSINESS_DATE,
        SUM(BOOKING_COUNT) AS TOTAL_BOOKINGS
    FROM FACT_BOOKINGS
    GROUP BY BUSINESS_DATE
),
DATE_SPINE AS (
    SELECT
        D.FULL_DATE AS BUSINESS_DATE,
        COALESCE(B.TOTAL_BOOKINGS, 0) AS TOTAL_BOOKINGS
    FROM DIM_DATE D
    LEFT JOIN DAILY_BOOKINGS B
        ON D.FULL_DATE = B.BUSINESS_DATE
    WHERE D.FULL_DATE BETWEEN
        (SELECT MIN(BUSINESS_DATE) FROM DAILY_BOOKINGS)
        AND
        (SELECT MAX(BUSINESS_DATE) FROM DAILY_BOOKINGS)
),
BASELINE AS (
    SELECT
        *,
        AVG(TOTAL_BOOKINGS) OVER (
            ORDER BY BUSINESS_DATE
            ROWS BETWEEN 30 PRECEDING AND 1 PRECEDING
        ) AS HISTORICAL_AVG,
        STDDEV_SAMP(TOTAL_BOOKINGS) OVER (
            ORDER BY BUSINESS_DATE
            ROWS BETWEEN 30 PRECEDING AND 1 PRECEDING
        ) AS HISTORICAL_STDDEV,
        COUNT(*) OVER (
            ORDER BY BUSINESS_DATE
            ROWS BETWEEN 30 PRECEDING AND 1 PRECEDING
        ) AS BASELINE_DAYS
    FROM DATE_SPINE
),
ANOMALY_SCORE AS (
    SELECT
        *,
        CASE
            WHEN BASELINE_DAYS = 30 THEN
                (TOTAL_BOOKINGS - HISTORICAL_AVG)
                / NULLIF(HISTORICAL_STDDEV, 0)
        END AS Z_SCORE
    FROM BASELINE
)
SELECT
    BUSINESS_DATE,
    TOTAL_BOOKINGS,
    ROUND(HISTORICAL_AVG, 2) AS HISTORICAL_AVG,
    ROUND(Z_SCORE, 2) AS Z_SCORE,
    CASE
        WHEN BASELINE_DAYS < 30
            THEN 'INSUFFICIENT_HISTORY'
        WHEN HISTORICAL_STDDEV = 0
            THEN 'ZERO_VARIANCE'
        WHEN Z_SCORE >= 3
            THEN 'DEMAND_SPIKE'
        WHEN Z_SCORE <= -3
            THEN 'DEMAND_DROP'
        ELSE 'NORMAL'
    END AS DEMAND_STATUS
FROM ANOMALY_SCORE
ORDER BY BUSINESS_DATE;
```

This example uses an illustrative three-standard-deviation threshold.

An anomaly indicates a need for investigation rather than definitive evidence of a business failure.

## 14. Weekday and Weekend Booking Analysis

Business question: How does booking activity vary by day of the week?

```sql
SELECT
    DAYOFWEEKISO(BOOKING_DATE) AS DAY_NUMBER,
    DAYNAME(BOOKING_DATE) AS DAY_NAME,
    CASE
        WHEN DAYOFWEEKISO(BOOKING_DATE) IN (6, 7)
            THEN 'WEEKEND'
        ELSE 'WEEKDAY'
    END AS DAY_CATEGORY,
    SUM(BOOKING_COUNT) AS TOTAL_BOOKINGS,
    SUM(TOTAL_AMOUNT) AS GROSS_BOOKING_VALUE,
    SUM(SERVICE_FEE) AS PLATFORM_FEES
FROM FACT_BOOKINGS
GROUP BY
    DAY_NUMBER,
    DAY_NAME,
    DAY_CATEGORY
ORDER BY DAY_NUMBER;
```

This measures booking activity by booking date, not actual occupied property nights.

## 15. Financial Leakage Analysis

Business question: Are recorded platform fees consistent with the configured fee policy?

The following example assumes TOTAL_AMOUNT is the applicable service-fee base.

```sql
WITH FEE_RECONCILIATION AS (
    SELECT
        BOOKING_ID,
        TOTAL_AMOUNT,
        SERVICE_FEE,
        ROUND(TOTAL_AMOUNT * 0.12, 2)
            AS EXPECTED_SERVICE_FEE,
        ROUND(TOTAL_AMOUNT * 0.12, 2)
            - SERVICE_FEE AS FEE_DIFFERENCE
    FROM FACT_BOOKINGS
)
SELECT
    SUM(EXPECTED_SERVICE_FEE) AS EXPECTED_FEES,
    SUM(SERVICE_FEE) AS RECORDED_FEES,
    SUM(FEE_DIFFERENCE) AS NET_DIFFERENCE,
    SUM(
        GREATEST(FEE_DIFFERENCE, 0)
    ) AS POTENTIAL_LEAKAGE,
    SUM(
        GREATEST(-FEE_DIFFERENCE, 0)
    ) AS EXCESS_CHARGES,
    SUM(
        ABS(FEE_DIFFERENCE)
    ) AS ABSOLUTE_DISCREPANCY,
    COALESCE(
        COUNT_IF(ABS(FEE_DIFFERENCE) > 0.01),
        0
    ) AS AFFECTED_BOOKINGS
FROM FEE_RECONCILIATION;
```

Absolute discrepancy prevents positive and negative financial differences from cancelling each other.

The independently implemented source-to-Gold financial tests remain the authoritative financial validation controls.

## 16. Self-Service Reporting Using OBT

Business question: How can analysts generate reports without reconstructing dimensional joins?

```sql
SELECT
    DATE_TRUNC('MONTH', BOOKING_DATE)::DATE
        AS BUSINESS_MONTH,
    SUM(BOOKING_COUNT) AS TOTAL_BOOKINGS,
    SUM(TOTAL_AMOUNT) AS GROSS_BOOKING_VALUE,
    SUM(SERVICE_FEE) AS PLATFORM_FEES,
    ROUND(
        SUM(TOTAL_AMOUNT)
        / NULLIF(SUM(BOOKING_COUNT), 0),
        2
    ) AS AVG_BOOKING_VALUE
FROM OBT
GROUP BY BUSINESS_MONTH
ORDER BY BUSINESS_MONTH;
```

OBT provides a simplified analytical interface while maintaining the intended booking-level grain.

## 17. Suggested Business Dashboard

The analytical queries can support a dedicated business performance dashboard.

| Dashboard Tile | Visualization |
|---|---|
| Total Bookings | KPI |
| Gross Booking Value | KPI |
| Platform Fees | KPI |
| Average Booking Value | KPI |
| Effective Take Rate | KPI |
| Monthly Financial Trend | Bar Chart |
| Month-over-Month Growth | Line Chart |
| Rolling Booking Demand | Line Chart |
| Top Hosts | Horizontal Bar Chart |
| Top Listings | Horizontal Bar Chart |
| Host Concentration | KPI |
| Listing ABC Segmentation | Bar Chart |
| Demand Anomaly Detection | Line Chart |
| Financial Leakage | KPI |

This is a proposed analytical dashboard specification, separate from the implemented data quality dashboard.

## 18. Analytical Limitations

| Metric | Additional Requirement |
|---|---|
| Occupancy Rate | Listing availability and occupied nights |
| Revenue per Available Night | Available listing nights |
| Average Daily Rate | Validated accommodation value and booked nights |
| Cancellation Rate | Validated booking status semantics |
| Customer Lifetime Value | Stable guest identifiers and transaction history |
| Customer Retention | Guest-level history |
| Booking Lead Time | Booking creation and check-in dates |
| Conversion Rate | Search, impression and booking events |
| Net Profitability | Refunds, host payouts and operating expenses |

Recorded booking amounts and service fees should not be interpreted as recognized accounting revenue without appropriate accounting and settlement data.

Historical dimension analysis depends on the available source history and implemented matching rules.

## 19. Advanced SQL Capabilities

| Capability | SQL Technique |
|---|---|
| Financial Aggregation | SUM, ROUND, NULLIF |
| Growth Analysis | LAG |
| Rolling Metrics | Window Frames |
| Calendar Analysis | Date Spine |
| Performance Ranking | DENSE_RANK, ROW_NUMBER |
| Concentration Analysis | Window Aggregations, HHI |
| Pareto Segmentation | Cumulative SUM |
| Anomaly Detection | AVG, STDDEV_SAMP, Z-score |
| Financial Leakage | Conditional Aggregation |
| Dimensional Analytics | Fact-to-Dimension Joins |
| Self-Service Analytics | OBT |

The SQL examples demonstrate analytical use cases rather than precomputed business results or deployed automated alerts.

[Back to README](../README.md)
