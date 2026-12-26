"""Stable content identities for metadata and checkpoints."""

import hashlib
import json
from pathlib import Path


def digest(obj: object) -> str:
    """Hash JSON content independently of dict key ordering."""
    return hashlib.sha256(
        json.dumps(obj, sort_keys=True, allow_nan=False).encode()
    ).hexdigest()


def candidate_digest(folder: Path) -> str:
    """Fingerprint the complete model and tokenizer without loading into memory."""
    files = {}
    for path in sorted(folder.iterdir()):
        if path.is_symlink() or not path.is_file():
            raise ValueError("Unexpected entry in saved candidate")
        with path.open("rb") as stream:
            files[path.name] = hashlib.file_digest(stream, "sha256").hexdigest()
    if not any(name.endswith(".safetensors") for name in files):
        raise ValueError("Missing candidate weights")
    return digest(files)
