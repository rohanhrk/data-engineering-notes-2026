# Architecture and Data Model

[Back to README](../README.md)

## 1. Architecture Overview

![Architecture Design](assets/architecture-design.png)

The Airbnb Cloud Analytics Platform follows a modular ELT architecture using AWS S3 for source storage, Snowflake for data warehousing and dbt for SQL-based transformations.

### Architecture Components

| Component | Responsibility |
|---|---|
| Source datasets | Provide booking, host and listing records |
| AWS S3 | Store source CSV files |
| AWS IAM | Authorize secure Snowflake storage access |
| Storage integration | Establish Snowflake access to AWS S3 |
| External stage | Reference source files and file formats |
| Snowflake Staging | Load source records |
| Bronze | Preserve source-aligned records |
| Validation | Apply business acceptance rules |
| Quarantine | Preserve rejected records |
| Silver | Produce trusted and standardized records |
| Snapshots | Preserve historical entity versions |
| Gold | Expose dimensional and analytical datasets |
| Monitoring | Store quality and reconciliation information |
| Snowsight | Visualize analytical and monitoring results |

## 2. Important Architecture Decisions

| Decision | Rationale |
|---|---|
| ELT instead of ETL | Execute SQL transformations directly inside Snowflake after ingestion |
| AWS S3 | Durable source storage and separation of storage from transformation |
| Snowflake storage integration | Avoid embedding AWS access keys in SQL ingestion commands |
| dbt Core | Modular SQL, dependency management, testing and documentation |
| Medallion Architecture | Separate source preservation, business cleansing and analytical consumption |
| Centralized validation | Reduce duplicated business acceptance rules |
| Quarantine | Preserve rejected records for investigation |
| Incremental processing | Reduce unnecessary processing of existing records |
| SCD Type 2 | Maintain historical entity versions |
| Dimensional modelling | Establish consistent analytical grain and relationships |
| OBT | Simplify analytical consumption |
| Native Snowflake monitoring | Reuse the existing warehouse without additional infrastructure |

## 3. Source Data Model

The source system contains three related datasets.

| Dataset | Business Key | Grain |
|---|---|---|
| Bookings | BOOKING_ID | One source booking record |
| Hosts | HOST_ID | One source host record |
| Listings | LISTING_ID | One source listing record |

### Source Relationships

```mermaid
erDiagram
    HOSTS ||--o{ LISTINGS : manages
    LISTINGS ||--o{ BOOKINGS : receives
```

A host can manage multiple listings, and each listing can receive multiple bookings.

Source-level duplicates may exist and are handled according to the configured validation and deduplication rules.

## 4. Medallion Architecture

### Staging Layer

Source CSV files are loaded into Snowflake using external stages and COPY INTO.

The staging layer acts as the ingestion boundary between AWS S3 and the transformation pipeline.

### Bronze Layer

| Model | Responsibility |
|---|---|
| bronze_bookings | Preserve source booking records |
| bronze_hosts | Preserve source host records |
| bronze_listings | Preserve source listing records |

Bronze models retain source-aligned information and support incremental processing where configured.

### Validation Layer

| Model | Responsibility |
|---|---|
| validate_bookings | Validate booking attributes and business rules |
| validate_hosts | Validate host attributes |
| validate_listings | Validate listing attributes and relationships |

The validation layer centralizes record acceptance and duplicate handling.

Records are classified as VALID, REJECTED or SUPERSEDED.

### Quarantine Layer

Rejected records are retained together with applicable failure reasons.

Quarantine supports:

- Root-cause investigation.
- Source data correction.
- Quality reporting.
- Controlled reprocessing.

Rejected records do not enter the trusted Silver population.

### Silver Layer

| Model | Responsibility |
|---|---|
| silver_bookings | Standardized bookings and financial calculations |
| silver_hosts | Trusted host profiles |
| silver_listings | Trusted listing attributes |

Silver provides the validated business entities required for dimensional modelling.

## 5. SCD Type 2 Historical Tracking

The platform uses dbt snapshots to maintain historical versions of bookings, hosts and listings.

| Snapshot | Purpose |
|---|---|
| dim_bookings | Preserve historical booking changes |
| dim_hosts | Preserve historical host versions |
| dim_listings | Preserve historical listing versions |

### Snapshot Metadata

| Column | Description |
|---|---|
| dbt_scd_id | Identifier for a historical record version |
| dbt_valid_from | Start of the version validity period |
| dbt_valid_to | End of the version validity period |
| dbt_updated_at | Timestamp associated with source change tracking |

### Example

| HOST_ID | HOST_STATUS | VALID_FROM | VALID_TO |
|---|---|---|---|
| H001 | Standard | 2025-01-01 | 2025-06-01 |
| H001 | Superhost | 2025-06-01 | NULL |

Both historical versions are preserved instead of overwriting the original record.

When an entity leaves the accepted Silver population, snapshot invalidation follows the configured deletion strategy.

Snapshot validity represents recorded source or warehouse change history. It does not automatically establish the actual business-effective date of a historical change.

Historical fact-to-dimension matching is subject to available source history and the implemented inferred-matching rules.

## 6. Dimensional Model

![Data Warehouse Model](assets/data-warehouse-model.png)

### Logical Star Schema

```mermaid
erDiagram
    DIM_DATE ||--o{ FACT_BOOKINGS : date_key
    DIM_HOSTS o|--o{ FACT_BOOKINGS : host_sk
    DIM_LISTINGS o|--o{ FACT_BOOKINGS : listing_sk

    FACT_BOOKINGS {
        string booking_id PK
        date booking_date
        string host_sk FK
        string listing_sk FK
        integer date_key FK
        decimal total_amount
        decimal service_fee
        integer booking_count
    }

    DIM_DATE {
        integer date_key PK
        date full_date
    }

    DIM_HOSTS {
        string dbt_scd_id PK
        string host_id
        timestamp dbt_valid_from
        timestamp dbt_valid_to
    }

    DIM_LISTINGS {
        string dbt_scd_id PK
        string listing_id
        timestamp dbt_valid_from
        timestamp dbt_valid_to
    }
```

This diagram represents logical relationships rather than an exhaustive physical column inventory.

DIM_BOOKINGS is maintained separately as historical booking state.

## 7. Fact Bookings

FACT_BOOKINGS maintains one row per accepted booking.

### Analytical Measures

| Measure | Description | Aggregation |
|---|---|---|
| BOOKING_COUNT | Booking transaction indicator | SUM |
| TOTAL_AMOUNT | Recorded booking value | SUM |
| SERVICE_FEE | Recorded or validated platform fee | SUM |

BOOKING_COUNT is maintained as one for each booking-level fact record.

### Dimension References

| Fact Column | Referenced Model | Referenced Key |
|---|---|---|
| HOST_SK | DIM_HOSTS | DBT_SCD_ID |
| LISTING_SK | DIM_LISTINGS | DBT_SCD_ID |
| DATE_KEY | DIM_DATE | DATE_KEY |

Surrogate keys distinguish historical dimension versions.

Business keys identify entities across historical versions.

Host-level and listing-level analytics should consolidate historical versions using HOST_ID and LISTING_ID rather than counting surrogate keys as independent entities.

## 8. One Big Table (OBT)

The OBT provides a denormalized analytical serving interface.

```text
FACT_BOOKINGS
    |
    +-- Host dimension attributes
    +-- Listing dimension attributes
    +-- Applicable calendar attributes
    |
    v
   OBT
```

OBT benefits:

- Simplified analytical queries.
- Reduced repeated dimensional joins.
- Convenient self-service reporting.
- Consistent booking-level analytical measures.

Trade-offs include duplicated dimensional attributes, additional storage and the need to reconcile denormalized results.

## 9. Fact vs OBT

| Characteristic | Fact and Dimensions | OBT |
|---|---|---|
| Data structure | Dimensional | Denormalized |
| Analytical grain | One booking | One booking |
| Attribute redundancy | Lower | Higher |
| Query complexity | Requires joins | Simplified |
| Historical dimensions | Explicit relationships | Flattened selected attributes |
| Primary users | Engineers and advanced analysts | Analysts and dashboard developers |

## 10. Financial Contract

The financial model uses validated booking amounts and a configured service-fee policy of 12%.

Financial validation covers:

- Independent calculation using accepted source inputs.
- Preservation of source financial attributes.
- Correct booking-level measures.
- Fee calculation validation.
- Fact-to-OBT reconciliation.

The configured comparison tolerance is 0.01 for applicable monetary checks.

Recorded booking values and fees are not equivalent to recognized accounting revenue or settled cash receipts.

## 11. Join Cardinality and Double-Counting Prevention

Analytical joins must preserve one row per booking.

Joining a fact record directly to every historical version of a dimension can multiply booking records and financial amounts.

Correct dimension relationships use the selected historical surrogate key.

```sql
SELECT
    F.BOOKING_ID,
    F.TOTAL_AMOUNT,
    H.HOST_ID
FROM FACT_BOOKINGS F
LEFT JOIN DIM_HOSTS H
    ON F.HOST_SK = H.DBT_SCD_ID;
```

Resolve the physical snapshot schema before executing the example.

## 12. Performance and Scalability

The design supports:

- Incremental processing where configured.
- Independent transformation models.
- Reusable SQL macros.
- Ephemeral intermediate transformations.
- Snowflake compute scaling.
- Reduced repeated business validation.
- Appropriate warehouse auto-suspend configuration.

Additional clustering, compute resources or materialized views should be justified by measured query performance.

## 13. Architecture Trade-offs

| Design | Benefit | Trade-off |
|---|---|---|
| ELT | Centralized SQL processing | Warehouse compute consumption |
| Incremental models | Reduced repeated processing | Requires reliable change identification |
| SCD Type 2 | Historical analysis | Increased data volume and join complexity |
| Quarantine | Traceability | Requires investigation and remediation |
| OBT | Simplified consumption | Attribute redundancy |
| Centralized validation | Consistent business rules | Requires a well-defined validation contract |

[Back to README](../README.md)
