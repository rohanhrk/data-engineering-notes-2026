import os
import csv
import io

from aws_connection import get_aws_session

session = get_aws_session()
s3_client = session.client('s3')

bucket_name = os.environ.get('P2P_S3_BUCKET')

object_key = 'samples/p2p/suppliers/suppliers.csv'

response = s3_client.get_object(Bucket=bucket_name, Key=object_key)

with response['Body'] as body:
    csv_content = body.read().decode('utf-8-sig')

csv_reader = csv.DictReader(io.StringIO(csv_content))

records = [row for row in csv_reader]

print(f"Bucket: {bucket_name}, Object Key: {object_key}")
print(f"Number of records: {len(records)}")
print("Object size:", response['ContentLength'], "bytes")

for record in records:
    print(record)

if len(records) != 3:
    raise ValueError("Unexpected supplier count.")

print("Sample data validation completed successfully.")