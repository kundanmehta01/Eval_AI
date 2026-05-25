"""
Storage Service
===============
Abstracts file I/O. Currently writes to local disk.
To migrate to S3: implement an S3StorageBackend class with the same interface
and swap it in get_storage_service().
"""
import os
import shutil
import uuid
import zipfile
from pathlib import Path
from typing import List

from app.core.config import get_settings

settings = get_settings()


class LocalStorageService:
    """Local filesystem storage backend."""

    def __init__(self, base_dir: str):
        self.base_dir = Path(base_dir)
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def save_file(self, file_bytes: bytes, original_filename: str) -> str:
        """
        Save bytes to disk with a unique name.
        Returns the relative file path (relative to upload_dir).
        """
        ext = Path(original_filename).suffix.lower()
        unique_name = f"{uuid.uuid4().hex}{ext}"
        dest = self.base_dir / unique_name
        dest.write_bytes(file_bytes)
        return str(dest)

    def extract_zip(self, zip_path: str) -> List[str]:
        """
        Extract a ZIP archive and return list of extracted file paths.
        Only extracts PDF and image files for safety.
        """
        allowed_extensions = {".pdf", ".png", ".jpg", ".jpeg", ".tiff", ".bmp"}
        extract_dir = self.base_dir / f"zip_{uuid.uuid4().hex}"
        extract_dir.mkdir(parents=True, exist_ok=True)

        extracted_paths: List[str] = []
        with zipfile.ZipFile(zip_path, "r") as zf:
            for member in zf.infolist():
                if member.is_dir():
                    continue
                ext = Path(member.filename).suffix.lower()
                if ext not in allowed_extensions:
                    continue
                # Sanitize path traversal
                safe_name = f"{uuid.uuid4().hex}{ext}"
                dest = extract_dir / safe_name
                dest.write_bytes(zf.read(member.filename))
                extracted_paths.append(str(dest))

        return extracted_paths

    def delete_file(self, file_path: str) -> None:
        """Delete a file if it exists."""
        path = Path(file_path)
        if path.exists() and path.is_file():
            path.unlink()

    def get_absolute_path(self, relative_path: str) -> Path:
        return Path(relative_path).resolve()


def get_storage_service() -> LocalStorageService:
    """FastAPI dependency / factory. Swap backend here for S3."""
    return LocalStorageService(settings.upload_dir)
