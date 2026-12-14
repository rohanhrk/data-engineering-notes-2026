import json
import logging
from datetime import datetime, timezone

import snowflake.connector

from config.settings import (
    SNOWFLAKE_ACCOUNT,
    SNOWFLAKE_USER,
    SNOWFLAKE_PASSWORD,
    SNOWFLAKE_ROLE,
    SNOWFLAKE_WAREHOUSE,
    SNOWFLAKE_DATABASE,
    SNOWFLAKE_MONITORING_SCHEMA,
    RUN_RESULTS_FILE,
    MANIFEST_FILE,
    LOG_LEVEL,
    PROJECT_NAME,
    ENVIRONMENT,
    validate_snowflake_config,
    validate_monitoring_config,
)


# ==================================================
# 1. CONFIGURATION
# ==================================================

DATA_LAYERS = {
    "SOURCE",
    "SOURCES",
    "STAGING",
    "BRONZE",
    "VALIDATION",
    "QUARANTINE",
    "SILVER",
    "GOLD",
    "SERVING",
    "MONITORING",
}

logger = logging.getLogger(__name__)


# ==================================================
# 2. READ JSON ARTIFACT
# ==================================================

def read_json(file_path):
    if not file_path.exists():
        raise FileNotFoundError(
            f"Artifact not found: {file_path}"
        )

    with file_path.open(encoding="utf-8") as file:
        return json.load(file)


# ==================================================
# 3. VALIDATE ARTIFACT CONSISTENCY
# ==================================================

def validate_artifacts(run_results, manifest):
    run_id = run_results.get("metadata", {}).get("invocation_id")
    manifest_run_id = manifest.get("metadata", {}).get("invocation_id")

    if not run_id:
        raise ValueError(
            "Invocation ID is missing from run_results.json."
        )

    if run_id != manifest_run_id:
        raise ValueError(
            "Artifact invocation IDs do not match. "
            "Possible stale or mismatched dbt artifacts."
        )

    return run_id


# ==================================================
# 4. SNOWFLAKE CONNECTION
# ==================================================

def get_connection():
    validate_snowflake_config()

    return snowflake.connector.connect(
        account=SNOWFLAKE_ACCOUNT,
        user=SNOWFLAKE_USER,
        password=SNOWFLAKE_PASSWORD,
        role=SNOWFLAKE_ROLE,
        warehouse=SNOWFLAKE_WAREHOUSE,
        database=SNOWFLAKE_DATABASE,
        schema=SNOWFLAKE_MONITORING_SCHEMA,
        paramstyle="pyformat",
        session_parameters={
            "QUERY_TAG": (
                f"{PROJECT_NAME}:{ENVIRONMENT}:dq_loader"
            ),
            "TIMEZONE": "UTC",
        },
    )


# ==================================================
# 5. IDENTIFY LOGICAL DATA LAYER
# ==================================================

def get_data_layer(resource):
    resource_type = resource.get("resource_type")
    schema = (resource.get("schema") or "").upper()

    if resource_type == "snapshot":
        return "GOLD"

    if resource_type == "source":
        if schema == "STAGING" or schema.endswith("_STAGING"):
            return "STAGING"

        return "SOURCE"

    file_path = resource.get("original_file_path") or ""

    path_parts = (
        file_path
        .replace("\\", "/")
        .upper()
        .split("/")
    )

    for part in path_parts:
        if part in DATA_LAYERS:
            return "SOURCE" if part == "SOURCES" else part

    if schema in DATA_LAYERS:
        return "SOURCE" if schema == "SOURCES" else schema

    for layer in sorted(DATA_LAYERS):
        if schema.endswith(f"_{layer}"):
            return "SOURCE" if layer == "SOURCES" else layer

    return "UNKNOWN"


# ==================================================
# 6. EXTRACT MODEL METADATA
# ==================================================

def get_model_details(test_node, manifest):
    nodes = manifest.get("nodes", {})
    sources = manifest.get("sources", {})

    dependencies = (
        test_node
        .get("depends_on", {})
        .get("nodes", [])
    )

    attached_node = test_node.get("attached_node")

    # Generic tests normally identify their primary
    # tested resource through attached_node.
    if attached_node:
        dependencies = [attached_node]

    resources = []

    for dependency in dependencies:
        resource = (
            nodes.get(dependency)
            or sources.get(dependency)
        )

        if resource:
            resources.append(resource)

    model_names = sorted({
        resource.get("name") or "UNKNOWN"
        for resource in resources
    })

    layers = {
        get_data_layer(resource)
        for resource in resources
    }

    model_name = ", ".join(model_names) or "UNKNOWN"

    if len(layers) == 1:
        data_layer = next(iter(layers))

    elif len(layers) > 1:
        data_layer = "CROSS_LAYER"

    else:
        data_layer = "UNKNOWN"

    return model_name, data_layer


# ==================================================
# 7. CONVERT TIMESTAMP TO UTC
# ==================================================

def parse_timestamp(timestamp):
    if not timestamp:
        return None

    parsed_timestamp = datetime.fromisoformat(
        timestamp.replace("Z", "+00:00")
    )

    if parsed_timestamp.tzinfo is None:
        parsed_timestamp = parsed_timestamp.replace(
            tzinfo=timezone.utc
        )

    return (
        parsed_timestamp
        .astimezone(timezone.utc)
        .replace(tzinfo=None)
    )


# ==================================================
# 8. GET TEST EXECUTION TIMESTAMP
# ==================================================

def get_executed_at(result, metadata):
    for timing in reversed(result.get("timing") or []):
        if timing.get("name") == "execute":
            completed_at = timing.get("completed_at")

            if completed_at:
                return parse_timestamp(completed_at)

    return parse_timestamp(
        metadata.get("generated_at")
    )


# ==================================================
# 9. EXTRACT DBT TEST RESULTS
# ==================================================

def extract_test_results():
    run_results = read_json(RUN_RESULTS_FILE)
    manifest = read_json(MANIFEST_FILE)

    run_id = validate_artifacts(
        run_results,
        manifest,
    )

    metadata = run_results["metadata"]
    nodes = manifest.get("nodes", {})

    records = []
    seen_test_ids = set()

    for result in run_results.get("results", []):
        test_id = result["unique_id"]

        # Ignore model, snapshot, seed and other
        # non-data-test execution results.
        if not test_id.startswith("test."):
            continue

        if test_id in seen_test_ids:
            raise ValueError(
                f"Duplicate test result: {test_id}"
            )

        seen_test_ids.add(test_id)

        test_node = nodes.get(test_id)

        if not test_node:
            raise ValueError(
                f"Test metadata not found: {test_id}"
            )

        test_name = test_node.get("name") or test_id

        model_name, data_layer = get_model_details(
            test_node,
            manifest,
        )

        test_metadata = (
            test_node.get("test_metadata")
            or {}
        )

        test_type = test_metadata.get("name") or "singular"

        status = str(
            result.get("status") or "unknown"
        ).lower()

        failure_count = result.get("failures")
        execution_time = result.get("execution_time")
        error_message = result.get("message")

        executed_at = get_executed_at(
            result,
            metadata,
        )

        records.append((
            run_id,
            test_id,
            test_name,
            model_name,
            data_layer,
            test_type,
            status,
            failure_count,
            execution_time,
            error_message,
            executed_at,
        ))

    logger.info(
        "Extracted %s test results for invocation %s",
        len(records),
        run_id,
    )

    return records


# ==================================================
# 10. PUBLISH RESULTS USING MERGE
# ==================================================

def publish_results(records):
    if not records:
        raise ValueError(
            "No dbt data test results found. "
            "Ensure dbt test or dbt build was executed "
            "before loading data quality results."
        )

    merge_sql = """
        MERGE INTO DQ_TEST_RESULTS AS TARGET
        USING (
            SELECT
                CAST(%s AS VARCHAR) AS RUN_ID,
                CAST(%s AS VARCHAR) AS TEST_ID,
                CAST(%s AS VARCHAR) AS TEST_NAME,
                CAST(%s AS VARCHAR) AS MODEL_NAME,
                CAST(%s AS VARCHAR) AS DATA_LAYER,
                CAST(%s AS VARCHAR) AS TEST_TYPE,
                CAST(%s AS VARCHAR) AS STATUS,
                CAST(%s AS NUMBER) AS FAILURE_COUNT,
                CAST(%s AS FLOAT) AS EXECUTION_TIME,
                CAST(%s AS VARCHAR) AS ERROR_MESSAGE,
                CAST(%s AS TIMESTAMP_NTZ) AS EXECUTED_AT
        ) AS SOURCE
        ON TARGET.RUN_ID = SOURCE.RUN_ID
        AND TARGET.TEST_ID = SOURCE.TEST_ID
        WHEN MATCHED THEN UPDATE SET
            TARGET.TEST_NAME = SOURCE.TEST_NAME,
            TARGET.MODEL_NAME = SOURCE.MODEL_NAME,
            TARGET.DATA_LAYER = SOURCE.DATA_LAYER,
            TARGET.TEST_TYPE = SOURCE.TEST_TYPE,
            TARGET.STATUS = SOURCE.STATUS,
            TARGET.FAILURE_COUNT = SOURCE.FAILURE_COUNT,
            TARGET.EXECUTION_TIME = SOURCE.EXECUTION_TIME,
            TARGET.ERROR_MESSAGE = SOURCE.ERROR_MESSAGE,
            TARGET.EXECUTED_AT = SOURCE.EXECUTED_AT,
            TARGET.INGESTED_AT = CURRENT_TIMESTAMP()
        WHEN NOT MATCHED THEN INSERT (
            RUN_ID,
            TEST_ID,
            TEST_NAME,
            MODEL_NAME,
            DATA_LAYER,
            TEST_TYPE,
            STATUS,
            FAILURE_COUNT,
            EXECUTION_TIME,
            ERROR_MESSAGE,
            EXECUTED_AT
        ) VALUES (
            SOURCE.RUN_ID,
            SOURCE.TEST_ID,
            SOURCE.TEST_NAME,
            SOURCE.MODEL_NAME,
            SOURCE.DATA_LAYER,
            SOURCE.TEST_TYPE,
            SOURCE.STATUS,
            SOURCE.FAILURE_COUNT,
            SOURCE.EXECUTION_TIME,
            SOURCE.ERROR_MESSAGE,
            SOURCE.EXECUTED_AT
        )
    """

    with get_connection() as connection:
        connection.autocommit(False)

        with connection.cursor() as cursor:
            try:
                cursor.executemany(
                    merge_sql,
                    records,
                )

                connection.commit()

            except Exception:
                connection.rollback()

                logger.exception(
                    "Failed to publish dbt test results."
                )

                raise

    logger.info(
        "[SUCCESS] %s test results published to Snowflake.",
        len(records),
    )

    return len(records)


# ==================================================
# 11. MAIN EXECUTION
# ==================================================

def main():
    logging.basicConfig(
        level=LOG_LEVEL,
        format="%(asctime)s | %(levelname)s | %(message)s",
    )

    validate_monitoring_config()

    logger.info("Reading dbt test results...")

    records = extract_test_results()

    return publish_results(records)


if __name__ == "__main__":
    main()