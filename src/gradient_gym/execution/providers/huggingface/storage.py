"""Private, per-attempt HF storage. Never remove a model repository."""

import hashlib
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from huggingface_hub.errors import BucketNotFoundError, EntryNotFoundError

from gradient_gym.artifacts.storage import Row


@dataclass
class Buckets:
    """Keep each attempt in its own private bucket, separate from model repositories."""

    api: Any

    def destination(self, account: str, key: str) -> str:
        """Derive a stable bucket name without allocating storage."""
        return f"{account}/gg-{key}"

    def stage(self, plan: Row, data: bytes) -> None:
        """Allocate an exclusive private bucket. Never reuse another attempt."""
        bucket = plan["bucket"]
        if hashlib.sha256(data).hexdigest() != plan["sha256"]:
            raise ValueError("Bundle changed")
        self.api.create_bucket(
            bucket, private=True, exist_ok=False, description=plan["staging_owner"]
        )
        if not self.api.bucket_info(bucket).private:
            raise ValueError("Bucket is not private")
        self.api.batch_bucket_files(
            bucket, add=[(data, "input/job.zip"), (b"ready", "output/ready")]
        )

    def cleanup(self, bucket: str, owner: str) -> str:
        """Check bucket identity, privacy and ownership before deletion."""
        try:
            info = self.api.bucket_info(bucket)
            if info.private and info.id == bucket and info.description == owner:
                self.api.delete_bucket(bucket, missing_ok=True)
                return "removed"
        except BucketNotFoundError:
            return "absent"
        return "inspect manually"

    def receipt(self, bucket: str, folder: Path) -> None:
        """Download both result and digest; missing output may still be flushing."""
        if not self.api.bucket_info(bucket).private:
            raise ValueError("Output bucket is not private")
        try:
            self.api.download_bucket_files(
                bucket,
                [
                    ("output/result.json", folder / "result.json"),
                    ("output/result.sha256", folder / "sha256"),
                ],
                raise_on_missing_files=True,
            )
        except EntryNotFoundError as exc:
            raise FileNotFoundError("Receipt not available yet") from exc

    def gradients(self, bucket: str, seen: set[str], folder: Path) -> list[Path]:
        """Download only unseen, bounded private observations."""
        from gradient_gym.artifacts.optimization import LIMIT, MAX

        if not self.api.bucket_info(bucket).private:
            raise ValueError("Expected private bucket")
        files = []
        for item in self.api.list_bucket_tree(bucket, prefix="output/", recursive=True):
            if (
                re.fullmatch(r"output/gradient-\d{8}\.json", item.path)
                and Path(item.path).name not in seen
                and 0 < item.size <= LIMIT
            ):
                files.append((item.path, folder / Path(item.path).name))
                if len(files) >= MAX + 1:
                    break
        if files:
            self.api.download_bucket_files(bucket, files, raise_on_missing_files=True)
        return [f for _, f in files]

    def journal(self, bucket: str, folder: Path) -> list[Path]:
        """Fetch only numbered event files and return them in sequence order."""
        if not self.api.bucket_info(bucket).private:
            raise ValueError("Expected private bucket")
        items = [
            (item.path, folder / Path(item.path).name)
            for item in self.api.list_bucket_tree(
                bucket, prefix="output/", recursive=True
            )
            if re.fullmatch(r"output/event-\d{8}\.json", item.path)
        ]
        if items:
            self.api.download_bucket_files(bucket, items, raise_on_missing_files=True)
        return [local for _, local in sorted(items)]
