import uuid
from pathlib import Path
import boto3
from app.domain.ports import StoragePort


class S3StorageAdapter(StoragePort):
    """Almacenamiento compatible con AWS S3 / Cloudflare R2 aislado por empresa."""

    def __init__(self, bucket: str, endpoint_url: str | None = None):
        self.bucket = bucket
        self.client = boto3.client("s3", endpoint_url=endpoint_url or None)

    def save(self, company_id: int, filename: str, content: bytes) -> str:
        safe_name = Path(filename).name
        key = f"company_{company_id}/{uuid.uuid4().hex}_{safe_name}"
        self.client.put_object(Bucket=self.bucket, Key=key, Body=content)
        return key

    def read(self, storage_key: str) -> bytes:
        resp = self.client.get_object(Bucket=self.bucket, Key=storage_key)
        return resp["Body"].read()

    def delete(self, storage_key: str) -> None:
        self.client.delete_object(Bucket=self.bucket, Key=storage_key)
