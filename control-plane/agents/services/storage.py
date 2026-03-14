import io
import os
import uuid

from django.conf import settings
from rest_framework.exceptions import ValidationError

try:
    import boto3
    from botocore.exceptions import BotoCoreError, ClientError
except Exception:  # pragma: no cover - explicit runtime check below
    boto3 = None
    BotoCoreError = ClientError = Exception


def _build_s3_client():
    if boto3 is None:
        raise ValidationError("boto3 is required for S3 uploads. Install boto3 in control-plane environment.")

    endpoint = os.getenv("LOCALSTACK_ENDPOINT", "http://localhost:4566")
    region = os.getenv("AWS_DEFAULT_REGION", "us-east-1")
    access_key = os.getenv("AWS_ACCESS_KEY_ID", "test")
    secret_key = os.getenv("AWS_SECRET_ACCESS_KEY", "test")

    return boto3.client(
        "s3",
        endpoint_url=endpoint,
        region_name=region,
        aws_access_key_id=access_key,
        aws_secret_access_key=secret_key,
    )


def _storage_target(agent_id: str, document_id: str, filename: str) -> tuple[str, str]:
    mode = os.getenv("S3_ISOLATION_MODE", "bucket").lower()
    safe_name = filename.replace("/", "_").replace("..", "")
    suffix = uuid.uuid4().hex[:8]

    if mode == "prefix":
        shared_bucket = os.getenv("S3_SHARED_BUCKET", "autorag-documents")
        key = f"agent-{agent_id}/documents/{document_id}-{suffix}-{safe_name}"
        return shared_bucket, key

    bucket_prefix = os.getenv("AGENT_BUCKET_PREFIX", "autorag-agent")
    bucket = f"{bucket_prefix}-{agent_id}".lower()
    key = f"documents/{document_id}-{suffix}-{safe_name}"
    return bucket, key


def _ensure_bucket(client, bucket: str):
    try:
        client.head_bucket(Bucket=bucket)
        return
    except ClientError as exc:
        code = str(exc.response.get("Error", {}).get("Code", ""))
        if code not in {"404", "NoSuchBucket", "NotFound"}:
            raise

    region = os.getenv("AWS_DEFAULT_REGION", "us-east-1")
    if region == "us-east-1":
        client.create_bucket(Bucket=bucket)
    else:
        client.create_bucket(
            Bucket=bucket,
            CreateBucketConfiguration={"LocationConstraint": region},
        )


def upload_document_to_s3(*, agent_id: str, document_id: str, uploaded_file) -> tuple[str, str, str]:
    client = _build_s3_client()
    bucket, key = _storage_target(agent_id, document_id, uploaded_file.name)

    try:
        _ensure_bucket(client, bucket)
        uploaded_file.seek(0)
        client.upload_fileobj(uploaded_file, bucket, key)
    except (BotoCoreError, ClientError) as exc:
        raise ValidationError(f"S3 upload failed: {exc}")

    return bucket, key, f"s3://{bucket}/{key}"


def parse_s3_reference(file_reference: str) -> tuple[str, str]:
    normalized = (file_reference or "").strip()
    if normalized.startswith("s3://"):
        normalized = normalized[5:]

    bucket, separator, key = normalized.partition("/")
    if not bucket or not separator or not key:
        raise ValidationError("Document storage reference must be stored as bucket/key or s3://bucket/key.")

    return bucket, key


def download_document_from_s3(*, file_reference: str) -> tuple[bytes, str, str]:
    client = _build_s3_client()
    bucket, key = parse_s3_reference(file_reference)
    stream = io.BytesIO()

    try:
        client.download_fileobj(bucket, key, stream)
    except (BotoCoreError, ClientError) as exc:
        raise ValidationError(f"S3 download failed: {exc}")

    return stream.getvalue(), bucket, key
