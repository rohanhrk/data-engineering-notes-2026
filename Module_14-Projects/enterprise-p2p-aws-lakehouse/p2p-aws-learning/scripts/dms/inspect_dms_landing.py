import argparse
import io
import json
import re
from collections import Counter
from datetime import datetime, timezone
from decimal import Decimal
from getpass import getpass
from pathlib import Path

import boto3
import psycopg
import pyarrow.parquet as pq

from psycopg import sql


PROFILE = "p2p-dev"
REGION = "ap-south-1"
TASK_ID = "p2p-dev-full-load-cdc"
SCHEMA = "p2p"

TABLES = (
    "departments",
    "suppliers",
    "items",
    "purchase_order_headers",
    "purchase_order_lines",
    "goods_reciepts",
    "invoices",
    "payments",
)

METADATA_COLUMNS = (
    "dms_operation",
    "dms_change_seq",
    "dms_stream_position",
    "dms_commit_timestamp",
)

NUMERIC_TYPES = {
    "smallint",
    "integer",
    "bigint",
    "numeric",
    "decimal",
}

LOB_CANDIDATES = {
    "text",
    "character varying",
    "character",
    "bytea",
    "json",
    "jsonb",
    "xml",
    "ARRAY",
    "USER-DEFINED",
}

ROOT = Path(__file__).resolve().parents[2]
EVIDENCE = ROOT / "artifacts" / "dms"

BASELINE_FILE = EVIDENCE / "source_baseline.json"
RECON_FILE = EVIDENCE / "full_load_reconciliation.json"
CDC_FILE = EVIDENCE / "cdc_validation.json"

EVIDENCE.mkdir(parents=True, exist_ok=True)

session = boto3.Session(
    profile_name=PROFILE,
    region_name=REGION,
)

dms = session.client("dms")
s3 = session.client("s3")


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def save_json(path, data):
    path.write_text(
        json.dumps(data, indent=2, default=str),
        encoding="utf-8",
    )


def load_json(path):
    require(path.exists(), f"Missing evidence file: {path}")

    return json.loads(
        path.read_text(encoding="utf-8-sig")
    )


def get_task():
    response = dms.describe_replication_tasks(
        Filters=[
            {
                "Name": "replication-task-id",
                "Values": [TASK_ID],
            }
        ]
    )

    tasks = response["ReplicationTasks"]

    require(
        len(tasks) == 1,
        "Expected exactly one DMS task.",
    )

    return tasks[0]


def get_s3_settings():
    task = get_task()

    response = dms.describe_endpoints(
        Filters=[
            {
                "Name": "endpoint-arn",
                "Values": [task["TargetEndpointArn"]],
            }
        ]
    )

    return response["Endpoints"][0]["S3Settings"]


def connect_source():
    user = input("RDS database username: ").strip()
    password = getpass("RDS database password: ")

    return psycopg.connect(
        host="127.0.0.1",
        port=15432,
        dbname="p2p_learning",
        user=user,
        password=password,
        sslmode="require",
        connect_timeout=10,
    )


def get_columns(cursor, table):
    cursor.execute(
        """
        SELECT
            column_name,
            data_type,
            character_maximum_length
        FROM information_schema.columns
        WHERE table_schema = %s
          AND table_name = %s
        ORDER BY ordinal_position
        """,
        (SCHEMA, table),
    )

    return [
        {
            "name": row[0],
            "type": row[1],
            "max_length": row[2],
        }
        for row in cursor.fetchall()
    ]


def get_primary_keys(cursor, table):
    cursor.execute(
        """
        SELECT a.attname
        FROM pg_index AS i
        JOIN pg_class AS c
            ON c.oid = i.indrelid
        JOIN pg_namespace AS n
            ON n.oid = c.relnamespace
        CROSS JOIN LATERAL
            unnest(i.indkey)
            WITH ORDINALITY AS k(attnum, position)
        JOIN pg_attribute AS a
            ON a.attrelid = c.oid
           AND a.attnum = k.attnum
        WHERE n.nspname = %s
          AND c.relname = %s
          AND i.indisprimary
          AND k.position <= i.indnkeyatts
        ORDER BY k.position
        """,
        (SCHEMA, table),
    )

    return [row[0] for row in cursor.fetchall()]


def key_token(values):
    return json.dumps(
        [None if value is None else str(value)
         for value in values],
        separators=(",", ":"),
    )


def capture_baseline():
    task = get_task()

    require(
        task["Status"] == "ready",
        "Capture the baseline before first task start.",
    )

    require(
        not BASELINE_FILE.exists(),
        "Baseline already exists. Preserve the original.",
    )

    settings = json.loads(
        task["ReplicationTaskSettings"]
    )

    target = settings["TargetMetadata"]

    limited_lob = target.get("LimitedSizeLobMode", False)
    lob_enabled = target.get("SupportLobs", False)
    lob_limit = int(target.get("LobMaxSize", 0)) * 1024

    require(
        lob_enabled and limited_lob and lob_limit > 0,
        "Review the deployed LOB configuration.",
    )

    print(f"Limited LOB limit: {lob_limit} bytes")

    baseline = {
        "captured_at": utc_now(),
        "task_arn": task["ReplicationTaskArn"],
        "lob_limit_bytes": lob_limit,
        "tables": {},
    }

    violations = []

    with connect_source() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SET TRANSACTION ISOLATION LEVEL
                REPEATABLE READ, READ ONLY
                """
            )

            cursor.execute("SHOW wal_level")

            require(
                cursor.fetchone()[0] == "logical",
                "PostgreSQL wal_level is not logical.",
            )

            for table in TABLES:
                relation = sql.Identifier(SCHEMA, table)

                columns = get_columns(cursor, table)
                keys = get_primary_keys(cursor, table)

                require(columns, f"Missing table: {table}")
                require(keys, f"Missing primary key: {table}")

                cursor.execute(
                    """
                    SELECT c.relreplident
                    FROM pg_class AS c
                    JOIN pg_namespace AS n
                        ON n.oid = c.relnamespace
                    WHERE n.nspname = %s
                      AND c.relname = %s
                    """,
                    (SCHEMA, table),
                )

                identity = cursor.fetchone()[0]

                require(
                    identity != "n",
                    f"Replica identity NOTHING: {table}",
                )

                numeric_columns = [
                    column["name"]
                    for column in columns
                    if column["type"] in NUMERIC_TYPES
                ]

                cursor.execute(
                    sql.SQL("SELECT COUNT(*) FROM {}").format(
                        relation
                    )
                )

                row_count = cursor.fetchone()[0]

                cursor.execute(
                    sql.SQL("SELECT {} FROM {}").format(
                        sql.SQL(", ").join(
                            map(sql.Identifier, keys)
                        ),
                        relation,
                    )
                )

                primary_keys = sorted(
                    key_token(row)
                    for row in cursor.fetchall()
                )

                numeric_totals = {}

                for column in numeric_columns:
                    cursor.execute(
                        sql.SQL(
                            """
                            SELECT
                                COALESCE(SUM({0}::numeric), 0),
                                COUNT({0})
                            FROM {1}
                            """
                        ).format(
                            sql.Identifier(column),
                            relation,
                        )
                    )

                    total, non_null = cursor.fetchone()

                    numeric_totals[column] = {
                        "sum": str(total),
                        "non_null": non_null,
                    }

                derived_totals = {}

                column_names = {
                    column["name"] for column in columns
                }

                if (
                    table == "purchase_order_lines"
                    and {"quantity", "unit_price"}
                    <= column_names
                ):
                    cursor.execute(
                        sql.SQL(
                            """
                            SELECT COALESCE(
                                SUM(
                                    quantity::numeric
                                    * unit_price::numeric
                                ),
                                0
                            )
                            FROM {}
                            """
                        ).format(relation)
                    )

                    derived_totals["line_amount"] = str(
                        cursor.fetchone()[0]
                    )

                lob_sizes = {}

                for column in columns:
                    if column["type"] not in LOB_CANDIDATES:
                        continue

                    identifier = sql.Identifier(
                        column["name"]
                    )

                    expression = (
                        identifier
                        if column["type"] == "bytea"
                        else sql.SQL("{}::text").format(
                            identifier
                        )
                    )

                    cursor.execute(
                        sql.SQL(
                            """
                            SELECT COALESCE(
                                MAX(octet_length({})), 0
                            )
                            FROM {}
                            """
                        ).format(expression, relation)
                    )

                    size = cursor.fetchone()[0]

                    lob_sizes[column["name"]] = size

                    if size > lob_limit:
                        violations.append(
                            {
                                "table": table,
                                "column": column["name"],
                                "actual_bytes": size,
                                "limit_bytes": lob_limit,
                            }
                        )

                baseline["tables"][table] = {
                    "row_count": row_count,
                    "columns": columns,
                    "primary_key": keys,
                    "primary_keys": primary_keys,
                    "numeric_totals": numeric_totals,
                    "derived_totals": derived_totals,
                    "lob_sizes": lob_sizes,
                }

                print(
                    f"[CHECKED] {table}: "
                    f"{row_count:,} rows | PK: {keys}"
                )

    baseline["lob_violations"] = violations

    if violations:
        save_json(
            EVIDENCE / "lob_violations.json",
            violations,
        )

        raise RuntimeError(
            "Potential LOB limit violation. "
            "Review before starting DMS."
        )

    save_json(BASELINE_FILE, baseline)

    print(f"\n[PASS] Source baseline: {BASELINE_FILE}")


def list_parquet_objects(table):
    settings = get_s3_settings()

    bucket = settings["BucketName"]
    folder = settings.get("BucketFolder", "").strip("/")

    prefix = "/".join(
        part for part in (folder, SCHEMA, table)
        if part
    ) + "/"

    paginator = s3.get_paginator("list_objects_v2")

    objects = []

    for page in paginator.paginate(
        Bucket=bucket,
        Prefix=prefix,
    ):
        for item in page.get("Contents", []):
            if item["Key"].lower().endswith(".parquet"):
                objects.append(item)

    return bucket, sorted(
        objects,
        key=lambda item: item["Key"],
    )


def classify_file(key):
    filename = Path(key).name

    if re.fullmatch(
        r"LOAD\s*[0-9A-F]+\.parquet",
        filename,
        flags=re.IGNORECASE,
    ):
        return "FULL_LOAD"

    if re.fullmatch(
        r"\d{8}-\d+\.parquet",
        filename,
        flags=re.IGNORECASE,
    ):
        return "CDC"

    raise RuntimeError(
        f"Unrecognized DMS filename: {filename}"
    )


def read_parquet(bucket, key):
    response = s3.get_object(
        Bucket=bucket,
        Key=key,
    )

    require(
        response.get("ServerSideEncryption") == "aws:kms",
        f"Object does not use expected SSE-KMS: {key}",
    )

    body = response["Body"]

    try:
        content = body.read()
    finally:
        body.close()

    return pq.ParquetFile(io.BytesIO(content))


def require_metadata(columns):
    missing = set(METADATA_COLUMNS) - set(columns)

    require(
        not missing,
        f"Missing metadata columns: {missing}",
    )


def inspect_table(table):
    bucket, objects = list_parquet_objects(table)

    print(f"\nTable: {SCHEMA}.{table}")
    print(f"Bucket: {bucket}")
    print(f"Parquet files: {len(objects)}")

    for item in objects:
        key = item["Key"]
        parquet = read_parquet(bucket, key)

        print(f"\nFile: {key}")
        print(f"Type: {classify_file(key)}")
        print(f"Size: {item['Size']:,} bytes")
        print(f"Rows: {parquet.metadata.num_rows:,}")
        print(f"Row groups: {parquet.num_row_groups}")
        print(parquet.schema_arrow)

        require_metadata(parquet.schema_arrow.names)

        metadata_sample = next(
            parquet.iter_batches(
                batch_size=5,
                columns=list(METADATA_COLUMNS),
            ),
            None,
        )

        if metadata_sample is not None:
            print(
                json.dumps(
                    metadata_sample.to_pylist(),
                    indent=2,
                    default=str,
                )
            )


def reconcile_full_load():
    baseline = load_json(BASELINE_FILE)
    task = get_task()

    require(
        task["ReplicationTaskArn"] == baseline["task_arn"],
        "Baseline belongs to another task.",
    )

    require(
        task["ReplicationTaskStats"]["FullLoadProgressPercent"]
        == 100,
        "Full load has not completed.",
    )

    paginator = dms.get_paginator(
        "describe_table_statistics"
    )

    statistics = {}

    for page in paginator.paginate(
        ReplicationTaskArn=task["ReplicationTaskArn"]
    ):
        for item in page["TableStatistics"]:
            statistics[
                (item["SchemaName"], item["TableName"])
            ] = item

    require(
        set(statistics)
        == {(SCHEMA, table) for table in TABLES},
        "DMS statistics contain an unexpected table set.",
    )

    report = {
        "checked_at": utc_now(),
        "tables": {},
    }

    overall_pass = True

    for table in TABLES:
        source = baseline["tables"][table]

        bucket, objects = list_parquet_objects(table)

        full_load_files = [
            item for item in objects
            if classify_file(item["Key"]) == "FULL_LOAD"
        ]

        row_count = 0
        key_counts = Counter()

        sums = {
            column: Decimal("0")
            for column in source["numeric_totals"]
        }

        non_null_counts = {
            column: 0
            for column in source["numeric_totals"]
        }

        derived_sums = {
            column: Decimal("0")
            for column in source["derived_totals"]
        }

        for item in full_load_files:
            parquet = read_parquet(bucket, item["Key"])

            available = set(parquet.schema_arrow.names)

            expected = {
                column["name"]
                for column in source["columns"]
            }

            require(
                expected <= available,
                f"Missing source columns in {item['Key']}",
            )

            require_metadata(available)

            read_columns = set(source["primary_key"])
            read_columns.update(sums)
            read_columns.add("dms_operation")

            for batch in parquet.iter_batches(
                batch_size=10000,
                columns=sorted(read_columns),
            ):
                for row in batch.to_pylist():
                    row_count += 1

                    require(
                        row["dms_operation"] == "INSERT",
                        "Unexpected operation in full load.",
                    )

                    values = [
                        row[column]
                        for column in source["primary_key"]
                    ]

                    require(
                        all(value is not None for value in values),
                        f"NULL primary key in {table}",
                    )

                    key_counts[key_token(values)] += 1

                    for column in sums:
                        value = row[column]

                        if value is not None:
                            sums[column] += Decimal(str(value))
                            non_null_counts[column] += 1

                    if "line_amount" in derived_sums:
                        quantity = row["quantity"]
                        price = row["unit_price"]

                        if quantity is not None and price is not None:
                            derived_sums["line_amount"] += (
                                Decimal(str(quantity))
                                * Decimal(str(price))
                            )

        expected_keys = set(source["primary_keys"])
        actual_keys = set(key_counts)

        missing_keys = expected_keys - actual_keys
        unexpected_keys = actual_keys - expected_keys

        duplicate_rows = sum(
            count - 1
            for count in key_counts.values()
            if count > 1
        )

        numeric_checks = {}

        for column, source_values in (
            source["numeric_totals"].items()
        ):
            expected_sum = Decimal(source_values["sum"])
            actual_sum = sums[column]

            numeric_checks[column] = {
                "source_sum": str(expected_sum),
                "landing_sum": str(actual_sum),
                "difference": str(actual_sum - expected_sum),
                "source_non_null": source_values["non_null"],
                "landing_non_null": non_null_counts[column],
                "passed": (
                    actual_sum == expected_sum
                    and non_null_counts[column]
                    == source_values["non_null"]
                ),
            }

        derived_checks = {}

        for column, expected in source["derived_totals"].items():
            actual = derived_sums[column]

            derived_checks[column] = {
                "source_sum": expected,
                "landing_sum": str(actual),
                "passed": actual == Decimal(expected),
            }

        stat = statistics[(SCHEMA, table)]

        passed = (
            row_count == source["row_count"]
            and row_count == stat["FullLoadRows"]
            and stat["TableState"] == "Table completed"
            and stat.get("FullLoadErrorRows", 0) == 0
            and not missing_keys
            and not unexpected_keys
            and duplicate_rows == 0
            and all(
                check["passed"]
                for check in numeric_checks.values()
            )
            and all(
                check["passed"]
                for check in derived_checks.values()
            )
        )

        report["tables"][table] = {
            "source_rows": source["row_count"],
            "dms_full_load_rows": stat["FullLoadRows"],
            "landing_rows": row_count,
            "full_load_files": len(full_load_files),
            "missing_keys": len(missing_keys),
            "unexpected_keys": len(unexpected_keys),
            "duplicate_rows": duplicate_rows,
            "numeric_checks": numeric_checks,
            "derived_checks": derived_checks,
            "passed": passed,
        }

        overall_pass = overall_pass and passed

        status = "PASS" if passed else "FAIL"

        print(
            f"[{status}] {table}: "
            f"source={source['row_count']:,}, "
            f"dms={stat['FullLoadRows']:,}, "
            f"landing={row_count:,}, "
            f"duplicates={duplicate_rows}"
        )

    report["passed"] = overall_pass

    save_json(RECON_FILE, report)

    require(
        overall_pass,
        f"Reconciliation failed. Review {RECON_FILE}",
    )

    print("\n[PASS] All eight tables reconciled.")


def validate_cdc(supplier_id, test_token):
    reconciliation = load_json(RECON_FILE)

    require(
        reconciliation["passed"],
        "Complete full-load reconciliation first.",
    )

    baseline = load_json(BASELINE_FILE)

    require(
        baseline["tables"]["suppliers"]["primary_key"]
        == ["supplier_id"],
        "Unexpected supplier primary key.",
    )

    require(
        key_token([supplier_id])
        not in baseline["tables"]["suppliers"]["primary_keys"],
        "CDC test ID belongs to the original source data.",
    )

    bucket, objects = list_parquet_objects("suppliers")

    events = []

    for item in objects:
        if classify_file(item["Key"]) != "CDC":
            continue

        parquet = read_parquet(bucket, item["Key"])

        require_metadata(parquet.schema_arrow.names)

        columns = [
            "supplier_id",
            "supplier_name",
            *METADATA_COLUMNS,
        ]

        for batch in parquet.iter_batches(
            batch_size=10000,
            columns=columns,
        ):
            for row in batch.to_pylist():
                if str(row["supplier_id"]) != str(supplier_id):
                    continue

                row["s3_key"] = item["Key"]
                events.append(row)

    for event in events:
        sequence = str(event["dms_change_seq"] or "")

        require(
            bool(re.fullmatch(r"\d{35}", sequence)),
            f"Invalid change sequence: {sequence}",
        )

        require(
            bool(event["dms_stream_position"]),
            "Missing CDC stream position.",
        )

        require(
            bool(event["dms_commit_timestamp"]),
            "Missing CDC commit timestamp.",
        )

        datetime.fromisoformat(
            str(event["dms_commit_timestamp"])
        )

    events.sort(
        key=lambda event: str(event["dms_change_seq"])
    )

    sequences = [
        str(event["dms_change_seq"])
        for event in events
    ]

    operations = [
        event["dms_operation"]
        for event in events
    ]

    expected_operations = [
        "INSERT",
        "UPDATE",
        "UPDATE",
        "DELETE",
    ]

    expected_names = [
        f"{test_token}_V1",
        f"{test_token}_V2",
        f"{test_token}_V3",
    ]

    report = {
        "checked_at": utc_now(),
        "supplier_id": supplier_id,
        "test_token": test_token,
        "events": events,
        "operations": operations,
        "expected_operations": expected_operations,
    }

    event_check = (
        operations == expected_operations
        and len(sequences) == len(set(sequences))
        and [
            event["supplier_name"]
            for event in events[:3]
        ] == expected_names
    )

    state = {}

    if event_check:
        for event in events:
            key = str(event["supplier_id"])

            if event["dms_operation"] == "DELETE":
                state.pop(key, None)
            else:
                state[key] = event["supplier_name"]

    with connect_source() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT COUNT(*)
                FROM p2p.suppliers
                WHERE supplier_id = %s
                """,
                (supplier_id,),
            )

            source_remaining = cursor.fetchone()[0]

    report["source_remaining"] = source_remaining
    report["replayed_remaining"] = len(state)

    report["passed"] = (
        event_check
        and source_remaining == 0
        and len(state) == 0
    )

    save_json(CDC_FILE, report)

    for event in events:
        print(
            event["dms_change_seq"],
            event["dms_operation"],
            event["supplier_name"],
        )

    require(
        report["passed"],
        f"CDC validation incomplete or failed: {CDC_FILE}",
    )

    print("\n[PASS] INSERT, UPDATE, UPDATE, DELETE")
    print("[PASS] Unique change sequences")
    print("[PASS] CDC metadata present")
    print("[PASS] Expected intermediate values")
    print("[PASS] Final replayed state matches source")


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "action",
        choices=[
            "baseline",
            "inspect",
            "reconcile",
            "cdc",
        ],
    )

    parser.add_argument(
        "--table",
        choices=TABLES,
        default="suppliers",
    )

    parser.add_argument(
        "--supplier-id",
        type=int,
    )

    parser.add_argument("--test-token")

    args = parser.parse_args()

    if args.action == "baseline":
        capture_baseline()

    elif args.action == "inspect":
        inspect_table(args.table)

    elif args.action == "reconcile":
        reconcile_full_load()

    elif args.action == "cdc":
        require(
            args.supplier_id is not None
            and bool(args.test_token),
            "CDC requires supplier ID and test token.",
        )

        validate_cdc(
            args.supplier_id,
            args.test_token,
        )


if __name__ == "__main__":
    main()