import logging

import boto3
from botocore.exceptions import BotoCoreError, ClientError

from config.settings import (
    AWS_PROFILE,
    AWS_REGION,
    AWS_S3_BUCKET,
    AWS_S3_PREFIX,
    AWS_S3_ENCRYPTION,
    DATA_DIR,
    LOG_LEVEL,
    validate_required_variables
)

DATASETS = ["hosts", "listings", "bookings"]

logging.basicConfig(
    level=LOG_LEVEL.upper(),
    format="%(asctime)s | %(levelname)s | %(message)s"
)

logger = logging.getLogger(__name__)


def create_s3_client():
    session = boto3.Session(
        profile_name=AWS_PROFILE or None,
        region_name=AWS_REGION
    )
    return session.client("s3")


def upload_dataset(s3_client, dataset):
    file_path = DATA_DIR / f"{dataset}.csv"
    s3_key = (
        f"{AWS_S3_PREFIX}/{dataset}/{dataset}.csv"
    )

    if not file_path.is_file():
        raise FileNotFoundError(
            f"File not found: {file_path}"
        )

    file_size = file_path.stat().st_size

    if file_size == 0:
        raise ValueError(
            f"Empty source file: {file_path}"
        )

    logger.info("Uploading %s", file_path.name)

    s3_client.upload_file(
        Filename=str(file_path),
        Bucket=AWS_S3_BUCKET,
        Key=s3_key,
        ExtraArgs={
            "ContentType": "text/csv",
            "ServerSideEncryption": AWS_S3_ENCRYPTION
        }
    )

    response = s3_client.head_object(
        Bucket=AWS_S3_BUCKET,
        Key=s3_key
    )

    uploaded_size = response["ContentLength"]

    if uploaded_size != file_size:
        raise ValueError(
            f"File size mismatch: {dataset}"
        )

    logger.info(
        "[SUCCESS] s3://%s/%s | %s bytes",
        AWS_S3_BUCKET,
        s3_key,
        uploaded_size
    )
    return uploaded_size


def main():
    validate_required_variables("AWS_S3_BUCKET")
    logger.info("Starting Airbnb S3 ingestion")
    s3_client = create_s3_client()

    successful = 0
    failed = 0
    total_bytes = 0

    for dataset in DATASETS:
        try:
            total_bytes += upload_dataset(
                s3_client,
                dataset
            )
            successful += 1
        except (
            ClientError,
            BotoCoreError,
            FileNotFoundError,
            ValueError
        ) as error:
            failed += 1
            logger.error(
                "[FAILED] %s | %s",
                dataset,
                error
            )

    logger.info("=" * 50)
    logger.info("INGESTION SUMMARY")
    logger.info("Successful datasets: %s", successful)
    logger.info("Failed datasets: %s", failed)
    logger.info(
        "Total uploaded: %.2f MB",
        total_bytes / (1024 * 1024)
    )
    logger.info("=" * 50)

    if failed:
        raise SystemExit(1)

    logger.info("Ingestion completed successfully")


if __name__ == "__main__":
    main()