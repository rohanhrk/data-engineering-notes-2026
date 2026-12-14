import os
from pathlib import Path
from datetime import date

from dotenv import load_dotenv

# ==================================================
# 1. PROJECT ROOT
# ==================================================
PROJECT_ROOT = Path(__file__).resolve().parent.parent

load_dotenv(
    PROJECT_ROOT / ".env",
    override=False
)

# ==================================================
# 2. PROJECT CONFIGURATION
# ==================================================
PROJECT_NAME = os.getenv(
    "PROJECT_NAME",
    "airbnb-cloud-analytics-platform"
)
ENVIRONMENT = os.getenv("ENVIRONMENT", "dev")
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()

# ==================================================
# 3. AWS CONFIGURATION
# ==================================================
AWS_PROFILE = os.getenv("AWS_PROFILE")
AWS_REGION = os.getenv(
    "AWS_REGION",
    "ap-south-1"
)
AWS_S3_BUCKET = os.getenv("AWS_S3_BUCKET")
AWS_S3_PREFIX = os.getenv(
    "AWS_S3_PREFIX",
    "landing"
).strip("/")
AWS_S3_ENCRYPTION = os.getenv(
    "AWS_S3_ENCRYPTION",
    "AES256"
)
AWS_KMS_KEY_ID = os.getenv("AWS_KMS_KEY_ID")

# ==================================================
# 4. SNOWFLAKE CONFIGURATION
# ==================================================
SNOWFLAKE_ACCOUNT = os.getenv("SNOWFLAKE_ACCOUNT")
SNOWFLAKE_USER = os.getenv("SNOWFLAKE_USER")
SNOWFLAKE_PASSWORD = (
    os.getenv("DBT_ENV_SECRET_SNOWFLAKE_PASSWORD")
    or os.getenv("SNOWFLAKE_PASSWORD")
)
SNOWFLAKE_ROLE = os.getenv("SNOWFLAKE_ROLE")
SNOWFLAKE_WAREHOUSE = os.getenv("SNOWFLAKE_WAREHOUSE")
SNOWFLAKE_DATABASE = os.getenv("SNOWFLAKE_DATABASE")
SNOWFLAKE_SCHEMA = os.getenv(
    "SNOWFLAKE_SCHEMA",
    "STAGING"
)
SNOWFLAKE_MONITORING_SCHEMA = os.getenv(
    "SNOWFLAKE_MONITORING_SCHEMA",
    "MONITORING"
)
SNOWFLAKE_QUERY_TAG = os.getenv(
    "SNOWFLAKE_QUERY_TAG",
    PROJECT_NAME
)

# ==================================================
# 5. DBT CONFIGURATION
# ==================================================
DBT_PROJECT_DIR = PROJECT_ROOT / os.getenv(
    "DBT_PROJECT_DIRECTORY",
    "airbnb_cloud_analytics_platform_project"
)
DBT_PROFILES_DIR = PROJECT_ROOT / os.getenv(
    "DBT_PROFILES_DIRECTORY",
    "airbnb_cloud_analytics_platform_project"
)
DBT_TARGET_DIR = DBT_PROJECT_DIR / os.getenv(
    "DBT_TARGET_DIRECTORY",
    "target"
)

DBT_TARGET = os.getenv("DBT_TARGET", "dev")
DBT_THREADS = int(os.getenv("DBT_THREADS", "4"))

RUN_RESULTS_FILE = DBT_TARGET_DIR / "run_results.json"
MANIFEST_FILE = DBT_TARGET_DIR / "manifest.json"
CATALOG_FILE = DBT_TARGET_DIR / "catalog.json"

# ==================================================
# 6. SYNTHETIC DATA CONFIGURATION
# ==================================================
NUM_HOSTS = int(os.getenv("NUM_HOSTS", "1000"))
NUM_LISTINGS = int(os.getenv("NUM_LISTINGS", "5000"))
NUM_BOOKINGS = int(os.getenv("NUM_BOOKINGS", "100000"))
RANDOM_SEED = int(os.getenv("RANDOM_SEED", "42"))

START_DATE = date.fromisoformat(
    os.getenv("DATA_START_DATE", "2024-01-01")
)
END_DATE = date.fromisoformat(
    os.getenv(
        "DATA_END_DATE",
        date.today().isoformat()
    )
)

DATA_DIR = PROJECT_ROOT / os.getenv(
    "DATA_DIRECTORY",
    "data"
)

# ==================================================
# 7. MONITORING CONFIGURATION
# ==================================================
ALERT_ENABLED = (
    os.getenv("ALERT_ENABLED", "false").lower()
    == "true"
)
ALERT_WEBHOOK_URL = os.getenv("ALERT_WEBHOOK_URL")

DQ_PASS_RATE_THRESHOLD = float(
    os.getenv("DQ_PASS_RATE_THRESHOLD", "95")
)
DQ_REJECTION_RATE_THRESHOLD = float(
    os.getenv("DQ_REJECTION_RATE_THRESHOLD", "5")
)


# ==================================================
# 8. ENVIRONMENT VALIDATION
# ==================================================
def validate_required_variables(*variables):
    missing = [
        variable
        for variable in variables
        if not (os.getenv(variable) or "").strip()
    ]

    if missing:
        raise ValueError(
            f"Missing environment variables: "
            f"{', '.join(missing)}"
        )


def validate_snowflake_config():
    validate_required_variables(
        "SNOWFLAKE_ACCOUNT",
        "SNOWFLAKE_USER",
        "SNOWFLAKE_ROLE",
        "SNOWFLAKE_WAREHOUSE",
        "SNOWFLAKE_DATABASE"
    )

    if not SNOWFLAKE_PASSWORD:
        raise ValueError(
            "Snowflake password is not configured."
        )


def validate_aws_config():
    validate_required_variables(
        "AWS_S3_BUCKET"
    )

    if AWS_S3_ENCRYPTION not in {
        "AES256",
        "aws:kms"
    }:
        raise ValueError(
            "Invalid AWS S3 encryption configuration."
        )


def validate_dbt_config():
    if not (DBT_PROJECT_DIR / "dbt_project.yml").is_file():
        raise FileNotFoundError(
            f"dbt_project.yml not found in {DBT_PROJECT_DIR}"
        )

    if not (DBT_PROFILES_DIR / "profiles.yml").is_file():
        raise FileNotFoundError(
            f"profiles.yml not found in {DBT_PROFILES_DIR}"
        )

    if DBT_THREADS < 1:
        raise ValueError(
            "DBT_THREADS must be greater than zero."
        )


def validate_data_config():
    if START_DATE > END_DATE:
        raise ValueError(
            "DATA_START_DATE cannot exceed DATA_END_DATE."
        )

    for name, value in {
        "NUM_HOSTS": NUM_HOSTS,
        "NUM_LISTINGS": NUM_LISTINGS,
        "NUM_BOOKINGS": NUM_BOOKINGS,
    }.items():
        if value < 1:
            raise ValueError(
                f"{name} must be greater than zero."
            )


def validate_monitoring_config():
    if not 0 <= DQ_PASS_RATE_THRESHOLD <= 100:
        raise ValueError(
            "DQ_PASS_RATE_THRESHOLD must be between 0 and 100."
        )

    if not 0 <= DQ_REJECTION_RATE_THRESHOLD <= 100:
        raise ValueError(
            "DQ_REJECTION_RATE_THRESHOLD must be "
            "between 0 and 100."
        )

    if ALERT_ENABLED and not ALERT_WEBHOOK_URL:
        raise ValueError(
            "ALERT_WEBHOOK_URL is required when "
            "ALERT_ENABLED is true."
        )