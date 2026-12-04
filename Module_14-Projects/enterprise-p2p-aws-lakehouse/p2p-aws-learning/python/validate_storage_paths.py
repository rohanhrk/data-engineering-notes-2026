
from aws_connection import get_aws_session

from storage_paths import (
    load_storage_config,
    get_bucket_name,
    get_storage_prefix,
    get_s3_uri
)


config = load_storage_config()

bucket_name = get_bucket_name()


# 1. Validate local path generation

for layer in ["landing", "bronze", "silver"]:

    print(f"\n{layer.upper()} LAYER")

    for table in config["source_tables"]:
        print(get_s3_uri(layer, table))


print("\nGOLD LAYER")
print(get_s3_uri("gold"))


# 2. Validate AWS bucket accessibility

session = get_aws_session()

s3 = session.client("s3")

s3.head_bucket(Bucket=bucket_name)

print("\nS3 bucket is accessible.")


# 3. Inspect existing layer objects

for layer in config["layers"]:

    prefix = get_storage_prefix(layer)

    response = s3.list_objects_v2(
        Bucket=bucket_name,
        Prefix=prefix,
        MaxKeys=1
    )

    has_objects = response["KeyCount"] > 0

    print(f"{layer}: has objects = {has_objects}")


print("\nStorage path validation passed.")

