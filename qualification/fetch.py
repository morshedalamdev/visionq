"""Verify image-analysis inputs and detector artifacts."""
import hashlib


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()
