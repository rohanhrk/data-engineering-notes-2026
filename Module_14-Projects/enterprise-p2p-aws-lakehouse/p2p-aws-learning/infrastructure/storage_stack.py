from aws_cdk import (
    Stack,
    aws_s3 as s3,
    RemovalPolicy,
    CfnOutput,
    Duration,
    aws_kms as kms,
    Tags
)
from constructs import Construct

class StorageStack(Stack):
    def __init__(self, scope: Construct, construct_id: str, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)

        self.storage_key = kms.Key(
            self,
            "P2PStorageKey",
            description="Encryption key for P2P lakehouse",
            enable_key_rotation=True,
            removal_policy=RemovalPolicy.RETAIN
        )

        Tags.of(self.storage_key).add(
            "Project", "P2P"
        )

        Tags.of(self.storage_key).add(
            "Purpose", "LakehouseEncryption"
        )
        
        self.learning_bucket = s3.Bucket(
            self,
            "P2PLearningBucket",
            bucket_name="p2p-dev-lakehouse-502244072893-ap-south-1",

            block_public_access=s3.BlockPublicAccess.BLOCK_ALL,
            
            encryption=s3.BucketEncryption.KMS,
            encryption_key=self.storage_key,
            bucket_key_enabled=True,

            versioned=True,
            
            enforce_ssl=True,
            removal_policy=RemovalPolicy.RETAIN,

            lifecycle_rules=[
                s3.LifecycleRule(
                    id="ExpireOldTestVersions",
                    prefix="samples/versioning/",
                    enabled=True,
                    noncurrent_version_expiration=Duration.days(30)
                )
            ]
        )


        # Output the bucket names
        CfnOutput(self, "LearningBucketName", value=self.learning_bucket.bucket_name)

        # Output the KMS key ARN
        CfnOutput(self, "StorageKeyArn", value=self.storage_key.key_arn)