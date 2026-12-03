from aws_cdk import (
    Stack,
    aws_s3 as s3,
    RemovalPolicy,
    CfnOutput
)
from constructs import Construct

class StorageStack(Stack):
    def __init__(self, scope: Construct, construct_id: str, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)

        self.learning_bucket = s3.Bucket(
            self,
            "P2PLearningBucket",
            bucket_name="p2p-dev-lakehouse-502244072893-ap-south-1",
            block_public_access=s3.BlockPublicAccess.BLOCK_ALL,
            encryption=s3.BucketEncryption.S3_MANAGED,
            enforce_ssl=True,
            removal_policy=RemovalPolicy.RETAIN,
        )


        # Output the bucket names
        CfnOutput(self, "LearningBucketName", value=self.learning_bucket.bucket_name)