# Airbnb Cloud Analytics Platform

An end-to-end, production-style cloud data engineering platform built using AWS, Snowflake, dbt and Python.

The platform transforms raw Airbnb booking, host and listing datasets into trusted, analytics-ready data products for business reporting, financial analysis and self-service analytics.

The project demonstrates cloud ingestion, ELT, incremental processing, Medallion Architecture, centralized data quality, SCD Type 2, dimensional modelling, financial reconciliation and data observability.

## Business Problem

A hospitality marketplace requires a reliable analytical platform to understand:

- Booking volume and demand trends.
- Gross booking value and platform service fees.
- Host and listing performance.
- Historical changes in business entities.
- Financial accuracy and reconciliation.
- Data quality and analytical reliability.

The platform addresses these requirements by transforming source datasets into governed and reusable analytical models.

## Architecture

![Airbnb Cloud Analytics Platform Architecture](docs/assets/architecture-design.png)

The pipeline follows an ELT architecture:

```text
Source CSV Files
       |
       v
AWS S3
       |
       v
Snowflake STAGING
       |
       v
Bronze
       |
       v
Validation -----> Quarantine
       |
       v
Silver
       |
       +--------> SCD Type 2 Snapshots
       |
       v
Gold: Facts, Dimensions and OBT
       |
       v
Business Analytics and Reporting
```

Data quality results and financial reconciliation metrics are persisted in the monitoring layer and visualized through Snowflake Snowsight.

## Technology Stack

| Technology | Purpose |
|---|---|
| AWS S3 | Cloud source data storage |
| AWS IAM | Secure storage access |
| Snowflake | Cloud data warehouse and SQL compute |
| dbt Core | Transformation, testing and lineage |
| Python | Pipeline execution and supporting utilities |
| SQL | Data transformation and analytics |
| Jinja | Reusable and dynamic SQL |
| uv | Python dependency management |
| Snowsight | Data quality monitoring and dashboards |
| Git & GitHub | Version control and collaboration |

## Data Model

![Airbnb Data Warehousing and Dimensional Model](docs/assets/data-warehouse-model.png)

The platform combines Medallion Architecture, dimensional modelling and denormalized analytical serving.

| Model | Grain |
|---|---|
| FACT_BOOKINGS | One row per accepted booking |
| DIM_DATE | One row per calendar date |
| DIM_HOSTS | One row per historical host version |
| DIM_LISTINGS | One row per historical listing version |
| DIM_BOOKINGS | One row per historical booking version |
| OBT | One row per accepted booking |

The fact table provides a structured dimensional model, while the One Big Table (OBT) simplifies self-service analytics.

## Key Engineering Features

- Secure AWS S3 to Snowflake ingestion using storage integration.
- Modular ELT pipelines using dbt.
- Bronze, Silver and Gold Medallion Architecture.
- Incremental processing and duplicate prevention.
- Centralized business validation and rejected-record quarantine.
- SCD Type 2 snapshots for historical tracking.
- Booking-level fact and dimension modelling.
- Reusable SQL macros and Jinja templating.
- Independent financial calculation validation.
- Fact-to-OBT financial reconciliation.
- Persistent data quality monitoring and historical trends.
- Advanced SQL analytics using Gold serving models.

## Data Quality and Monitoring

![Snowflake Data Quality Monitoring Dashboard](docs/assets/dq-dashboard.png)

The monitoring dashboard provides visibility into:

- Data quality scores and execution coverage.
- Source acceptance and rejected-record classifications.
- Historical quality trends and failure investigation.
- Financial reconciliation.
- Current dimension coverage.

### Demonstrated Execution Results

| Metric | Result |
|---|---:|
| Booking population displayed | 100,000 |
| Data quality score | 100% |
| Execution coverage | 100% |
| Source acceptance rate | 100% |
| Current dimension coverage | 100% |

Results represent a demonstrated successful execution, not permanent service-level guarantees.

## Business Analytics

The Gold layer supports:

- Gross booking value and platform fee analysis.
- Monthly and rolling booking trends.
- Month-over-month business growth.
- Host and listing performance ranking.
- Revenue concentration and Pareto segmentation.
- Statistical demand anomaly analysis.
- Financial leakage and reconciliation analysis.

Sample analytical SQL queries are available in the [Business Analytics Guide](docs/04_business_analytics.md).

## Quick Start

```bash
git clone <repository-url>
cd airbnb-cloud-analytics-platform

uv sync

uv run python -m scripts.run_dbt
```

AWS, Snowflake and dbt must be configured before executing the pipeline.

See the [Development Guide and Runbook](docs/02_development_and_runbook.md) for complete setup and execution instructions.

## Project Documentation

| Documentation | Description |
|---|---|
| [Architecture and Data Model](docs/01_architecture_and_data_model.md) | Architecture, design decisions, data model and SCD Type 2 |
| [Development Guide and Runbook](docs/02_development_and_runbook.md) | Setup, file references, execution, development and troubleshooting |
| [Data Quality and Monitoring](docs/03_data_quality_and_monitoring.md) | Validation, quarantine, testing, reconciliation and observability |
| [Business Analytics](docs/04_business_analytics.md) | Business metric definitions and advanced analytical SQL queries |

## Future Enhancements

- Automated email alerting and pipeline SLA monitoring.
- Dedicated business performance dashboards and aggregation models.
- Automated CI/CD using GitHub Actions.
- Power BI and Tableau integration.
- Data masking and advanced governance.
- Warehouse cost and performance monitoring.

## Author

**Rohan Hazarika**

Data Engineering Portfolio Project

Technologies: AWS · Snowflake · dbt · Python · SQL

This is an independent portfolio implementation using Airbnb-style datasets and is not an official Airbnb production system.
