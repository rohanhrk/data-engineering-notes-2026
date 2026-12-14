# Data Quality and Monitoring

[Back to README](../README.md)

## 1. Overview

Data quality is implemented as a core engineering capability rather than a separate reporting activity.

The platform combines centralized validation, rejected-record quarantine, dbt testing, financial reconciliation and persistent monitoring.

## 2. Data Quality Architecture

```mermaid
flowchart TD
    A[STAGING] --> B[Bronze]
    B --> C[Centralized Validation]
    C -->|VALID| D[Silver]
    C -->|REJECTED| E[Quarantine]
    C -->|SUPERSEDED| F[Classification Evidence]
    D --> G[Gold Models]
    G --> H[Financial Reconciliation]
    B --> I[dbt Tests]
    C --> I
    G --> I
    H --> I
    I --> J[Execution Artifacts]
    J --> K[Monitoring Publication]
    K --> L[MONITORING]
    L --> M[Snowsight Dashboard]
```

## 3. Centralized Validation

The validation layer owns applicable business acceptance rules.

This avoids independently implementing the same business rules throughout Bronze, Silver and Gold models.

Downstream tests protect structural integrity, transformation correctness and financial accuracy.

### Record Classification

| Status | Description | Downstream Treatment |
|---|---|---|
| VALID | Accepted business record | Eligible for Silver |
| REJECTED | Record violates quality requirements | Retained for investigation |
| SUPERSEDED | Record replaced by an authoritative version | Excluded from current accepted population |

### Quality Dimensions

| Dimension | Description |
|---|---|
| Completeness | Required attributes are present |
| Uniqueness | Intended business keys are preserved |
| Validity | Values satisfy configured business rules |
| Consistency | Related records remain logically consistent |
| Referential integrity | Required relationships are valid |
| Accuracy | Calculated values match expected business values |

## 4. Quarantine

Rejected records retain applicable failure reasons.

Quarantine enables:

- Identification of invalid source records.
- Root-cause investigation.
- Source system remediation.
- Rejected-record reporting.
- Controlled reprocessing.

Rejected records are excluded from the trusted Silver population.

## 5. dbt Testing Strategy

The platform uses generic and singular tests.

| Test Category | Purpose |
|---|---|
| Not Null | Validate mandatory attributes |
| Unique | Detect duplicate keys |
| Relationships | Validate model references |
| Accepted Values | Validate configured domains |
| Classification Consistency | Validate status and failure-reason consistency |
| Transformation Integrity | Validate calculated and standardized attributes |
| Financial Accuracy | Compare expected and recorded financial measures |
| Reconciliation | Validate consistency between analytical models |

### Example Uniqueness Assertion

```sql
SELECT
    BOOKING_ID,
    COUNT(*) AS RECORD_COUNT
FROM {{ ref('fact_bookings') }}
GROUP BY BOOKING_ID
HAVING COUNT(*) > 1
```

A singular dbt test returns records that violate the expected condition.

The example demonstrates a test pattern and is not an instruction to duplicate an existing uniqueness test.

## 6. Financial Validation

The financial model includes a configured 12% service-fee policy.

Applicable financial checks use a monetary tolerance of 0.01.

### Financial Test Responsibilities

| Test | Responsibility |
|---|---|
| assert_silver_financial_calculation | Independently verify accepted Silver financial measures |
| assert_fact_financial_calculation | Independently verify Gold fact financial measures |
| assert_booking_fee_calculation | Validate the configured service-fee calculation |

Independent financial validation should use the authoritative source inputs rather than comparing two outputs derived from the same calculation.

## 7. Fact-to-OBT Reconciliation

The reconciliation framework validates that denormalization preserves booking records and financial measures.

### Reconciliation Controls

- Record counts.
- Unique booking counts.
- Total booking measures.
- Recorded booking amounts.
- Recorded platform fees.
- Dimension coverage.
- Booking-level discrepancies where applicable.

### Example Aggregate Reconciliation

```sql
WITH FACT_METRICS AS (
    SELECT
        COUNT(*) AS RECORD_COUNT,
        SUM(BOOKING_COUNT) AS TOTAL_BOOKINGS,
        SUM(TOTAL_AMOUNT) AS TOTAL_AMOUNT,
        SUM(SERVICE_FEE) AS SERVICE_FEE
    FROM GOLD.FACT_BOOKINGS
),
OBT_METRICS AS (
    SELECT
        COUNT(*) AS RECORD_COUNT,
        SUM(BOOKING_COUNT) AS TOTAL_BOOKINGS,
        SUM(TOTAL_AMOUNT) AS TOTAL_AMOUNT,
        SUM(SERVICE_FEE) AS SERVICE_FEE
    FROM GOLD.OBT
)
SELECT
    F.RECORD_COUNT AS FACT_RECORDS,
    O.RECORD_COUNT AS OBT_RECORDS,
    F.TOTAL_BOOKINGS AS FACT_BOOKINGS,
    O.TOTAL_BOOKINGS AS OBT_BOOKINGS,
    F.TOTAL_AMOUNT - O.TOTAL_AMOUNT
        AS AMOUNT_DIFFERENCE,
    F.SERVICE_FEE - O.SERVICE_FEE
        AS FEE_DIFFERENCE,
    CASE
        WHEN F.RECORD_COUNT = O.RECORD_COUNT
            AND F.TOTAL_BOOKINGS = O.TOTAL_BOOKINGS
            AND ABS(
                F.TOTAL_AMOUNT - O.TOTAL_AMOUNT
            ) <= 0.01
            AND ABS(
                F.SERVICE_FEE - O.SERVICE_FEE
            ) <= 0.01
        THEN 'MATCHED'
        ELSE 'MISMATCH'
    END AS RECONCILIATION_STATUS
FROM FACT_METRICS F
CROSS JOIN OBT_METRICS O;
```

Aggregate reconciliation does not prove that every individual booking matches. Booking-level assertions are required for stronger validation.

## 8. Monitoring Framework

The monitoring layer persists data quality results and reconciliation metrics in Snowflake.

```text
dbt Execution
    |
    +-- manifest.json
    +-- run_results.json
    |
    v
Data Quality Results Publication
    |
    v
Snowflake MONITORING
    |
    v
Snowsight Dashboard
```

### Execution Artifacts

| Artifact | Purpose |
|---|---|
| manifest.json | Model definitions, dependencies and metadata |
| run_results.json | Execution outcomes, timing and test results |
| dbt.log | Detailed troubleshooting information |

run_results.json represents the latest applicable dbt invocation and can be overwritten by subsequent commands.

Monitoring publication must preserve the intended execution results before they are replaced.

## 9. Snowsight Dashboard

![Snowflake Data Quality Dashboard](assets/dq-dashboard.png)

### Dashboard Components

| Tile | Monitoring Responsibility |
|---|---|
| Quality Score | Overall displayed quality performance |
| Execution Coverage | Expected quality check coverage |
| Quality Category Status | Native, Silver and Gold quality results |
| Source Acceptance Rate | Accepted source record population |
| Source Record Classifications | VALID, REJECTED and SUPERSEDED records |
| Rejected Record Analysis | Rejected-record investigation |
| Historical Quality Trend | Quality performance across runs |
| Failure Investigation | Failed quality checks |
| Fact-to-OBT Reconciliation | Analytical consistency |
| Current Dimension Coverage | Current dimension availability |

## 10. Demonstrated Results

| Metric | Demonstrated Result |
|---|---:|
| Quality Score | 100% |
| Execution Coverage | 100% |
| Source Acceptance Rate | 100% |
| Displayed Booking Population | 100,000 |
| Current Dimension Coverage | 100% |

The dashboard demonstrates a successful execution snapshot.

These results do not guarantee that every future source batch will pass validation.

## 11. Failure Investigation

When a quality check fails:

1. Identify the affected execution.
2. Identify the failed model or assertion.
3. Review the failure details.
4. Inspect rejected or mismatched records.
5. Determine the root cause.
6. Correct the source data or transformation logic.
7. Execute the affected model and relevant tests.
8. Validate reconciliation.
9. Review monitoring results.

## 12. Quality Validation Scenarios

| Scenario | Expected Result |
|---|---|
| Duplicate business key | Detected or resolved according to validation rules |
| Missing mandatory identifier | Rejected |
| Invalid business attribute | Classified according to acceptance rules |
| Invalid source relationship | Detected |
| Updated historical entity | New historical version when applicable |
| Entity leaves accepted population | Snapshot invalidation according to configuration |
| Incorrect booking amount | Financial validation failure |
| Incorrect service fee | Fee validation failure |
| Fact duplication | Grain or reconciliation failure |
| Missing dimension relationship | Coverage issue identified |

## 13. Monitoring and Alerting Enhancements

The implemented dashboard supports monitoring and failure investigation.

Potential extensions include:

| Enhancement | Status |
|---|---|
| Automated email notifications | Planned |
| Pipeline execution failure alerts | Planned |
| Source freshness monitoring | Planned |
| SLA monitoring | Planned |
| Notification deduplication | Planned |
| Warehouse cost monitoring | Planned |
| Business metric anomaly alerts | Planned |

Snowflake-native alerts and notification integrations can extend the existing monitoring architecture without introducing a separate external alerting platform.

[Back to README](../README.md)
