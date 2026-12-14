import logging
import os
import subprocess
import sys
from pathlib import Path

from config.settings import (
    DBT_PROJECT_DIR,
    DBT_PROFILES_DIR,
    DBT_TARGET_DIR,
    DBT_TARGET,
    DBT_THREADS,
    RUN_RESULTS_FILE,
    LOG_LEVEL,
    SNOWFLAKE_PASSWORD,
    validate_snowflake_config,
    validate_dbt_config,
)

from scripts.load_dq_results import (
    extract_test_results,
    publish_results,
)

# ==================================================
# 1. LOGGING CONFIGURATION
# ==================================================
logger = logging.getLogger(__name__)

# ==================================================
# 2. DBT COMMAND CONFIGURATION
# ==================================================
MONITORED_COMMANDS = {
    "build",
    "test",
}

THREADED_COMMANDS = {
    "build",
    "run",
    "test",
    "snapshot",
    "seed",
    "compile",
}


# ==================================================
# 3. GET DBT EXECUTABLE
# ==================================================
def get_dbt_executable():
    executable_name = (
        "dbt.exe"
        if sys.platform == "win32"
        else "dbt"
    )
    executable = (
        Path(sys.executable).parent
        / executable_name
    )

    if not executable.is_file():
        raise FileNotFoundError(
            f"dbt executable not found: {executable}"
        )

    return str(executable)


# ==================================================
# 4. BUILD DBT COMMAND
# ==================================================
def build_command(arguments):
    command_name = arguments[0]
    command = [
        get_dbt_executable(),
        *arguments,
        "--project-dir",
        str(DBT_PROJECT_DIR),
        "--profiles-dir",
        str(DBT_PROFILES_DIR),
        "--target",
        DBT_TARGET,
    ]

    if command_name in THREADED_COMMANDS:
        command.extend([
            "--threads",
            str(DBT_THREADS),
        ])

    if command_name in MONITORED_COMMANDS:
        command.extend([
            "--target-path",
            str(DBT_TARGET_DIR),
        ])

    return command


# ==================================================
# 5. PREPARE ENVIRONMENT
# ==================================================
def prepare_environment():
    environment = os.environ.copy()

    if SNOWFLAKE_PASSWORD:
        environment["DBT_ENV_SECRET_SNOWFLAKE_PASSWORD"] = (
            SNOWFLAKE_PASSWORD
        )

    return environment


# ==================================================
# 6. EXECUTE DBT
# ==================================================
def execute_dbt(arguments):
    command = build_command(arguments)

    logger.info(
        "Executing dbt command: %s",
        arguments[0]
    )
    logger.info(
        "DBT project: %s",
        DBT_PROJECT_DIR
    )
    logger.info(
        "DBT target: %s",
        DBT_TARGET
    )

    result = subprocess.run(
        command,
        cwd=DBT_PROJECT_DIR,
        env=prepare_environment(),
        check=False,
    )

    logger.info(
        "DBT execution completed with exit code: %s",
        result.returncode
    )

    return result.returncode


# ==================================================
# 7. PUBLISH DATA QUALITY RESULTS
# ==================================================
def publish_dq_results():
    if not RUN_RESULTS_FILE.is_file():
        logger.error(
            "Fresh run_results.json was not generated."
        )
        return False

    try:
        records = extract_test_results()
        publish_results(records)

        logger.info(
            "Data quality results published successfully."
        )
        return True

    except Exception:
        logger.exception(
            "Failed to publish data quality results."
        )
        return False


# ==================================================
# 8. MAIN EXECUTION
# ==================================================
def main():
    logging.basicConfig(
        level=LOG_LEVEL,
        format=(
            "%(asctime)s | "
            "%(levelname)s | "
            "%(message)s"
        ),
    )

    validate_dbt_config()
    validate_snowflake_config()

    arguments = sys.argv[1:] or ["build"]
    command_name = arguments[0]
    capture_results = (
        command_name in MONITORED_COMMANDS
    )

    # Prevent stale artifact ingestion.
    if capture_results:
        RUN_RESULTS_FILE.unlink(
            missing_ok=True
        )

    # Execute dbt.
    dbt_exit_code = execute_dbt(arguments)
    monitoring_success = True

    # Publish test results even if dbt fails.
    if capture_results:
        monitoring_success = publish_dq_results()

    # Preserve the original dbt failure code.
    if dbt_exit_code != 0:
        logger.error(
            "DBT execution failed."
        )
        return dbt_exit_code

    # DBT succeeded, but monitoring failed.
    if not monitoring_success:
        logger.error(
            "DBT succeeded, but monitoring failed."
        )
        return 1

    logger.info(
        "Pipeline execution completed successfully."
    )

    return 0


if __name__ == "__main__":
    sys.exit(main())