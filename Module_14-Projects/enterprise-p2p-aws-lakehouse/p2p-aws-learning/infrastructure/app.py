import os
from pathlib import Path

import aws_cdk as cdk
from dotenv import load_dotenv

from storage_stack import StorageStack
from ingestion_stack import IngestionStack


PROJECT_ROOT = Path(__file__).resolve().parents[1]

load_dotenv(PROJECT_ROOT / ".env")


account_id = os.getenv("P2P_AWS_ACCOUNT_ID")

if not account_id or not account_id.isdigit() or len(account_id) != 12:
    raise ValueError(
        "Missing or invalid P2P_AWS_ACCOUNT_ID in .env"
    )

print(f"Target AWS account: {account_id}")
print("Target AWS region: ap-south-1")


app = cdk.App()


storage_stack = StorageStack(
    app,
    "P2PStorageStack"
)


ingestion_stack = IngestionStack(
    app,
    "P2PIngestionStack",
    env=cdk.Environment(
        account=account_id,
        region="ap-south-1"
    )
)


app.synth()