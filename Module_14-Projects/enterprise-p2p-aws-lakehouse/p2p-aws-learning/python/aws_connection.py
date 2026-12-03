import os
from pathlib import Path

import boto3
from dotenv import load_dotenv

load_dotenv(
    Path(__file__).resolve().parent.parent / ".env"
)

def get_aws_session():
    
    return boto3.Session(
        profile_name=os.environ["AWS_PROFILE"],
        region_name=os.environ["AWS_DEFAULT_REGION"]
    )

