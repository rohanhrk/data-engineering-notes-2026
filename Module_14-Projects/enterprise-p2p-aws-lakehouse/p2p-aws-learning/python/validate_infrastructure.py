import os
import json
from pathlib import Path
from datetime import datetime, timezone

from db_connection import get_connection
from aws_connection import get_aws_session

from storage_paths import (
    get_bucket_name,
    load_storage_config
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent

CONFIG_PATH = PROJECT_ROOT / "config" / "infrastructure_config.json"

with open(CONFIG_PATH, mode='r', encoding='utf-8') as file:
    config = json.load(file)

results = []

def check(name, actual, expected):
    passed = actual == expected

    result = {
        "check": name,
        "expected": expected,
        "actual": actual,
        "status": "PASS" if passed else "FAIL"
    }

    results.append(result)

    print(f"[{result['status']}] {name}")

    if not passed:
        print(f"  Expected: {expected}")
        print(f"  Actual: {actual}")

    return passed

def run_validation(name, validation_function):
    try:
        validation_function()

    except Exception as error:
        results.append(
            {
                "check": name,
                "status": "FAIL",
                "error_type": type(error).__name__
            }
        )

        print(
            f"[FAIL] {name}: "
            f"{type(error).__name__}"
        )

def validate_postgresql():
    pg_config = config["postgresql"]
    storage_config = load_storage_config()

    expected_tables = set(
        storage_config["source_tables"]
    )

    expected_schema_name = pg_config["schema"]
    expected_database_name = pg_config["database"]

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT current_database()")

            actual_database_name = cur.fetchone()[0]

            check(
                "postgreSQL database",
                actual_database_name,
                expected_database_name
            )

            cur.execute(
            """
                SELECT table_name
                FROM information_schema.tables
                WHERE table_schema = %s
                AND table_type = 'BASE TABLE'
            """,
            (expected_schema_name,)            
            )


            actual_tables = {
                row[0] for row in cur.fetchall()
            }

            missing_tables = sorted(expected_tables - actual_tables)

            check(
                "Expected source tables exist",
                missing_tables,
                []
            )


            check(
                "Minimum source table count",
                len(expected_tables & actual_tables)
                >= pg_config["minimum_source_tables"],
                True
            )

            cur.execute(
                """
                    SELECT table_name
                    FROM information_schema.table_constraints
                    WHERE table_schema = %s
                    AND constraint_type = 'PRIMARY KEY'
                """,
                (expected_schema_name,)
            )

            tables_with_pk = {
                row[0] for row in cur.fetchall()
            }

            missing_pk = sorted(expected_tables - tables_with_pk)

            check(
                "Source tables have primary keys",
                missing_pk,
                []
            )


def validate_aws():

    aws_config = config["aws"]

    session = get_aws_session()

    sts = session.client("sts")

    identity = sts.get_caller_identity()

    expected_account = os.environ["P2P_AWS_ACCOUNT_ID"]

    check(
        "AWS account",
        identity["Account"],
        expected_account
    )

    check(
        "AWS session region",
        session.region_name,
        aws_config["region"]
    )

    expected_role_prefix = (
        f"arn:aws:sts::{expected_account}:"
        f"assumed-role/{aws_config['developer_role']}/"
    )

    check(
        "Developer role",
        identity["Arn"].startswith(
            expected_role_prefix
        ),
        True
    )


def validate_s3():

    aws_config = config["aws"]

    session = get_aws_session()

    s3 = session.client("s3")

    bucket = get_bucket_name()

    owner = os.environ["P2P_AWS_ACCOUNT_ID"]

    params = {
        "Bucket": bucket,
        "ExpectedBucketOwner": owner
    }

    s3.head_bucket(**params)

    check("S3 bucket accessible", True, True)

    location = s3.get_bucket_location(**params)

    check(
        "S3 bucket region",
        location["LocationConstraint"],
        aws_config["region"]
    )

    versioning = s3.get_bucket_versioning(**params)

    check(
        "S3 versioning",
        versioning.get("Status", "NotEnabled"),
        aws_config["versioning"]
    )

    encryption = s3.get_bucket_encryption(**params)

    rule = encryption[
        "ServerSideEncryptionConfiguration"
    ]["Rules"][0]

    encryption_settings = rule[
        "ApplyServerSideEncryptionByDefault"
    ]

    check(
        "Default encryption",
        encryption_settings["SSEAlgorithm"],
        aws_config["encryption"]
    )

    check(
        "Expected KMS key",
        encryption_settings.get("KMSMasterKeyID"),
        os.environ["P2P_KMS_KEY_ARN"]
    )

    check(
        "S3 Bucket Key",
        rule.get("BucketKeyEnabled", False),
        aws_config["bucket_key_enabled"]
    )

    public_access = s3.get_public_access_block(
        **params
    )["PublicAccessBlockConfiguration"]

    check(
        "Public access blocked",
        all(public_access.values()),
        True
    )

    lifecycle = (
        s3.get_bucket_lifecycle_configuration(
            **params
        )
    )

    active_rules = [
        item for item in lifecycle["Rules"]
        if item["Status"] == "Enabled"
    ]

    check(
        "Enabled lifecycle rule count",
        len(active_rules),
        1
    )

    test_rule = next(
        (
            item for item in active_rules
            if item["ID"]
            == aws_config["lifecycle_rule_id"]
        ),
        {}
    )

    check(
        "Lifecycle rule enabled",
        test_rule.get("Status"),
        "Enabled"
    )

    prefix = test_rule.get("Filter")

    if prefix is None:
        prefix = {
            "Prefix": test_rule.get("Prefix")
        }

    check(
        "Lifecycle filter",
        prefix,
        {"Prefix": aws_config["lifecycle_prefix"]}
    )

    check(
        "Noncurrent version expiration",
        test_rule.get(
            "NoncurrentVersionExpiration", {}
        ),
        {
            "NoncurrentDays":
                aws_config["noncurrent_expiration_days"]
        }
    )

    check(
        "No unexpected lifecycle actions",
        sorted(
            set(test_rule) & {
                "Expiration",
                "Transitions",
                "NoncurrentVersionTransitions",
                "AbortIncompleteMultipartUpload"
            }
        ),
        []
    )

def write_report():
    passed = sum(
        item["status"] == "PASS"
        for item in results
    )

    failed = (
        item["status"] == "FAIL"
        for item in results
    )

    overall_status = (
        "PASS"
        if failed == 0 and passed > 0
        else "FAIL"
    )

    report = {
        "validated_at": datetime.now(timezone.utc).isoformat(),
        "overall_status": overall_status,
        "total_checks": len(results),
        "passed_check": passed,
        "failed_check": failed,
        "results": results
    }

    REPORT_DIR = PROJECT_ROOT / "reports"

    REPORT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    REPORT_PATH = REPORT_DIR / "infrastructure_validation.json"

    with open(REPORT_PATH, mode='w', encoding="utf-8") as file:
        json.dump(report, file, indent=4)

    
def write_report():

    passed = sum(
        item["status"] == "PASS"
        for item in results
    )

    failed = sum(
        item["status"] == "FAIL"
        for item in results
    )

    overall_status = (
        "PASS"
        if failed == 0 and passed > 0
        else "FAIL"
    )

    report = {
        "validated_at": datetime.now(
            timezone.utc
        ).isoformat(),
        "overall_status": overall_status,
        "total_checks": len(results),
        "passed_checks": passed,
        "failed_checks": failed,
        "results": results
    }

    report_dir = PROJECT_ROOT / "reports"

    report_dir.mkdir(
        parents=True,
        exist_ok=True
    )

    report_path = (
        report_dir
        / "infrastructure_validation.json"
    )

    with report_path.open(
        "w", encoding="utf-8"
    ) as file:

        json.dump(report, file, indent=4)

    print("\n--- VALIDATION SUMMARY ---")
    print("Total checks:", len(results))
    print("Passed:", passed)
    print("Failed:", failed)
    print("Overall status:", overall_status)
    print("Report:", report_path)

    return overall_status


def main():

    results.clear()

    run_validation(
        "PostgreSQL validation",
        validate_postgresql
    )

    run_validation(
        "AWS identity validation",
        validate_aws
    )

    run_validation(
        "S3 security validation",
        validate_s3
    )

    status = write_report()

    if status != "PASS":
        raise SystemExit(1)


if __name__ == "__main__":
    main()

