from uuid import uuid4

from aws_connection import get_aws_session
from storage_paths import get_bucket_name


session = get_aws_session()

s3 = session.client("s3")

bucket_name = get_bucket_name()

test_id = uuid4().hex

object_key = (
    f"samples/versioning/{test_id}/supplier.csv"
)


# 1. Upload the first version

response_v1 = s3.put_object(
    Bucket=bucket_name,
    Key=object_key,
    Body=b"supplier_id,city\n9001,Guwahati\n",
    ContentType="text/csv"
)

version_1 = response_v1["VersionId"]

print("Version 1:", version_1)


# 2. Upload the second version

response_v2 = s3.put_object(
    Bucket=bucket_name,
    Key=object_key,
    Body=b"supplier_id,city\n9001,Bengaluru\n",
    ContentType="text/csv"
)

version_2 = response_v2["VersionId"]

print("Version 2:", version_2)

if version_1 == version_2:
    raise ValueError("Object versions are identical.")


# 3. Read both versions

for version_id in [version_1, version_2]:

    response = s3.get_object(
        Bucket=bucket_name,
        Key=object_key,
        VersionId=version_id
    )

    with response["Body"] as body:
        content = body.read().decode("utf-8")

    print("\nVersion:", version_id)
    print("Encryption:", response["ServerSideEncryption"])
    print(content)


# 4. Validate the current version

response = s3.get_object(
    Bucket=bucket_name,
    Key=object_key
)

with response["Body"] as body:
    current_content = body.read().decode("utf-8")

if current_content != "supplier_id,city\n9001,Bengaluru\n":
    raise ValueError("Unexpected current version.")

print("Test object:", object_key)
print("S3 versioning test passed.")
