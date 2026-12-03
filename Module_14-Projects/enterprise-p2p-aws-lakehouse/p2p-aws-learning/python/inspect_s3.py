from aws_connection import get_aws_session


session = get_aws_session()

s3 = session.client("s3")

response = s3.list_buckets()

buckets = response["Buckets"]

print(f"Total S3 buckets: {len(buckets)}")

for bucket in buckets:

    bucket_name = bucket["Name"]

    creation_date = bucket["CreationDate"]

    print(f"Bucket: {bucket_name}")
    print(f"Creation date: {creation_date}")
    print("-" * 30)

if buckets:

    bucket_name = input(
        "Enter bucket name to inspect: "
    )

    available_buckets = [
        bucket["Name"] for bucket in buckets
    ]

    print(available_buckets)
    if bucket_name not in available_buckets:
        raise ValueError("Invalid bucket name.")

    response = s3.list_objects_v2(
        Bucket=bucket_name,
        MaxKeys=10
    )

    objects = response.get("Contents", [])

    for obj in objects:

        print("Object key:", obj["Key"])
        print("Size in bytes:", obj["Size"])
        print("-" * 30)

    print("Objects returned:", len(objects))

else:
    print("No S3 buckets available to inspect.")


