import os
import aws_cdk as cdk

from storage_stack import StorageStack
from ingestion_stack import IngestionStack

app = cdk.App()

storage_stack = StorageStack(app, "P2PStorageStack")

ingestion_stack = IngestionStack(
    app,
    "P2PIngestionStack",
    env=cdk.Environment(
        account=os.environ["CDK_DEFAULT_ACCOUNT"],
        region="ap-south-1"
    )
)

app.synth()