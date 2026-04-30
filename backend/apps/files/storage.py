import boto3
from django.conf import settings


def get_s3_client():
    """
    Return a boto3 S3 client for server-side operations (intake, export).
    Uses the internal Docker endpoint (minio:9000).
    """
    return boto3.client(
        "s3",
        endpoint_url=settings.S3_ENDPOINT_URL,
        aws_access_key_id=settings.S3_ACCESS_KEY,
        aws_secret_access_key=settings.S3_SECRET_KEY,
        region_name="us-east-1",
        use_ssl=settings.S3_USE_SSL,
    )


def _get_public_s3_client():
    """
    Return a boto3 S3 client that generates URLs reachable by the browser.
    In local dev this is localhost:9010; in production it matches S3_ENDPOINT_URL.
    """
    return boto3.client(
        "s3",
        endpoint_url=settings.S3_PUBLIC_URL,
        aws_access_key_id=settings.S3_ACCESS_KEY,
        aws_secret_access_key=settings.S3_SECRET_KEY,
        region_name="us-east-1",
        use_ssl=settings.S3_USE_SSL,
    )


def generate_presigned_upload_url(key, content_type, expires_in=3600):
    client = _get_public_s3_client()
    return client.generate_presigned_url(
        "put_object",
        Params={
            "Bucket": settings.S3_BUCKET_NAME,
            "Key": key,
            "ContentType": content_type,
        },
        ExpiresIn=expires_in,
    )


def generate_presigned_download_url(key, expires_in=3600):
    client = _get_public_s3_client()
    return client.generate_presigned_url(
        "get_object",
        Params={
            "Bucket": settings.S3_BUCKET_NAME,
            "Key": key,
        },
        ExpiresIn=expires_in,
    )
