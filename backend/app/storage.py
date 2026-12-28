"""Storage abstraction supporting local temp disk storage and optional S3-compatible object storage."""

import shutil
from pathlib import Path
from typing import Optional

from app.config import get_settings
from app.security import safe_resolve_within

settings = get_settings()


class StorageBackend:
    def __init__(self):
        self.base_dir = settings.storage_path
        self.backend = settings.storage_backend.lower()
        self._s3_client = None

    @property
    def s3_client(self):
        if self._s3_client is None and self.backend == "s3":
            import boto3
            self._s3_client = boto3.client(
                "s3",
                endpoint_url=settings.s3_endpoint_url or None,
                aws_access_key_id=settings.s3_access_key_id,
                aws_secret_access_key=settings.s3_secret_access_key,
                region_name=settings.s3_region,
            )
        return self._s3_client

    def job_dir(self, job_id: str) -> Path:
        p = safe_resolve_within(self.base_dir, f"jobs/{job_id}")
        p.mkdir(parents=True, exist_ok=True)
        return p

    def inputs_dir(self, job_id: str) -> Path:
        p = self.job_dir(job_id) / "inputs"
        p.mkdir(parents=True, exist_ok=True)
        return p

    def outputs_dir(self, job_id: str) -> Path:
        p = self.job_dir(job_id) / "outputs"
        p.mkdir(parents=True, exist_ok=True)
        return p

    def save_output(self, job_id: str, local_path: Path, filename: str) -> str:
        """Persist output locally or upload to S3 and return storage_key."""
        storage_key = f"jobs/{job_id}/outputs/{filename}"
        if self.backend == "s3" and self.s3_client:
            self.s3_client.upload_file(str(local_path), settings.s3_bucket_name, storage_key)
            return storage_key
        dest = safe_resolve_within(self.base_dir, storage_key)
        dest.parent.mkdir(parents=True, exist_ok=True)
        if local_path.resolve() != dest.resolve():
            shutil.copy2(local_path, dest)
        return storage_key

    def resolve_local_path(self, storage_key: str) -> Optional[Path]:
        """Return a readable local Path (downloading from S3 into cache if needed)."""
        local_path = safe_resolve_within(self.base_dir, storage_key)
        if local_path.exists():
            return local_path
        if self.backend == "s3" and self.s3_client:
            local_path.parent.mkdir(parents=True, exist_ok=True)
            try:
                self.s3_client.download_file(settings.s3_bucket_name, storage_key, str(local_path))
                return local_path
            except Exception:
                return None
        return None

    def delete_job_files(self, job_id: str) -> None:
        job_path = safe_resolve_within(self.base_dir, f"jobs/{job_id}")
        if job_path.exists():
            shutil.rmtree(job_path, ignore_errors=True)
        if self.backend == "s3" and self.s3_client:
            try:
                resp = self.s3_client.list_objects_v2(
                    Bucket=settings.s3_bucket_name,
                    Prefix=f"jobs/{job_id}/",
                )
                objs = [{"Key": o["Key"]} for o in resp.get("Contents", [])]
                if objs:
                    self.s3_client.delete_objects(
                        Bucket=settings.s3_bucket_name,
                        Delete={"Objects": objs},
                    )
            except Exception:
                pass


storage = StorageBackend()

