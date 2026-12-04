from aws_connection import get_aws_session
from storage_paths import get_bucket_name

session = get_aws_session()
s3 = session.client("s3")
bucket_name = get_bucket_name()

# 1. Check versioning status of the bucket
versioning_response = s3.get_bucket_versioning(Bucket=bucket_name)
versioning_status = versioning_response.get("Status", "Not Enabled")
if versioning_status != "Enabled":
    raise ValueError(f"Bucket '{bucket_name}' does not have versioning enabled. Current status: {versioning_status}")

# 2. Check default encryption status of the bucket
encryption_response = s3.get_bucket_encryption(Bucket=bucket_name)
rules = encryption_response["ServerSideEncryptionConfiguration"]["Rules"]
rule = rules[0]
algorithm = rule["ApplyServerSideEncryptionByDefault"]["SSEAlgorithm"]

bucket_key_enabled = rule.get(
    "BucketKeyEnabled", False
)

print("Encryption:", algorithm)
print("Bucket key enabled:", bucket_key_enabled)

if algorithm != "aws:kms":
    raise ValueError("SSE-KMS is not configured.")

if not bucket_key_enabled:
    raise ValueError("S3 Bucket Key is not enabled.")

# 3. Check lifecycle rules
lifecycle = s3.get_bucket_lifecycle_configuration(
    Bucket=bucket_name
)

for rule in lifecycle["Rules"]:
    print("\nRule ID:", rule["ID"])
    print("Status:", rule["Status"])
    print("Filter:", rule.get("Filter", {}))

    expiration = rule.get(
        "NoncurrentVersionExpiration", {}
    )

    print(
        "Noncurrent expiration days:",
        expiration.get("NoncurrentDays")
    )

# 4. check public access protection

public_access = s3.get_public_access_block(
    Bucket=bucket_name
)

settings = public_access[
    "PublicAccessBlockConfiguration"
]

if not all(settings.values()):
    raise ValueError(
        "Public access is not completely blocked"
    )

print("\nPublic access blocked: True")
print("Security checks completed.")


