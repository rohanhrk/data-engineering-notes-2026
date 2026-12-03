from aws_connection import get_aws_session

session = get_aws_session()

sts = session.client("sts")

identity = sts.get_caller_identity()

print("AWS connected successfully")
print("Account:", identity["Account"])
print("Identity:", identity["Arn"])
print("Region:", session.region_name)

s3 = session.client("s3")

response = s3.list_buckets()

buckets =  response["Buckets"]

print("Available s3 buckets:", len(buckets))

for bucket in buckets:
    print(bucket["Name"])