import boto3
from botocore.client import Config
import uuid
import os


AWS_ACCESS_KEY_ID = os.getenv("AWS_ACCESS_KEY_ID")
AWS_SECRET_ACCESS_KEY = os.getenv("AWS_SECRET_ACCESS_KEY")
AWS_BUCKET_NAME = os.getenv("AWS_BUCKET_NAME")
AWS_REGION = os.getenv("AWS_REGION", "us-east-1")

s3_client = boto3.client(
    "s3",
    aws_access_key_id=AWS_ACCESS_KEY_ID,
    aws_secret_access_key=AWS_SECRET_ACCESS_KEY,
    region_name=AWS_REGION,
    config=Config(signature_version='s3v4')
)

def generate_presigned_url(file_name: str, expiration=3600):
    """
    Generate a signed URL for secure access to an S3 object.
    """
    return s3_client.generate_presigned_url(
        'get_object',
        Params={'Bucket': AWS_BUCKET_NAME, 'Key': file_name},
        ExpiresIn=expiration
    )

def upload_file(file_bytes, file_extension="jpg"):
    """
    Upload a file to S3 and return the file name.
    """
    file_name = f"{uuid.uuid4()}.{file_extension}"
    s3_client.put_object(
        Bucket=AWS_BUCKET_NAME,
        Key=file_name,
        Body=file_bytes,
        ACL='private'  # Make file private
    )
    return file_name
