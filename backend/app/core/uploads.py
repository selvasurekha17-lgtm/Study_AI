"""Secure file upload validation (extension, size, magic bytes, safe path)."""

import re
import uuid
from pathlib import Path

from fastapi import HTTPException, UploadFile, status

from app.config import settings

ALLOWED_ANSWER_EXTENSIONS = {".jpg", ".jpeg", ".png", ".pdf"}
ALLOWED_PAPER_EXTENSIONS = {".pdf"}

MAGIC_SIGNATURES = {
    ".jpg": [b"\xff\xd8\xff"],
    ".jpeg": [b"\xff\xd8\xff"],
    ".png": [b"\x89PNG\r\n\x1a\n"],
    ".pdf": [b"%PDF"],
}


def sanitize_filename(filename: str) -> str:
    name = Path(filename or "upload").name
    return re.sub(r"[^A-Za-z0-9._-]", "_", name)[:120]


def validate_magic_bytes(data: bytes, ext: str) -> bool:
    sigs = MAGIC_SIGNATURES.get(ext, [])
    if not sigs:
        return False
    return any(data.startswith(sig) for sig in sigs)


async def save_validated_upload(
    file: UploadFile,
    subdir: str,
    allowed_extensions: set[str],
    max_bytes: int | None = None,
) -> dict:
    """Validate and persist an uploaded file outside any public static directory."""
    max_size = max_bytes or settings.max_upload_bytes
    original_name = sanitize_filename(file.filename or "file")
    ext = Path(original_name).suffix.lower()

    if ext not in allowed_extensions:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file type '{ext}'. Allowed: {', '.join(sorted(allowed_extensions))}",
        )

    content = await file.read()
    if len(content) == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty.",
        )
    if len(content) > max_size:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds maximum size of {max_size // (1024 * 1024)} MB.",
        )
    if not validate_magic_bytes(content, ext):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File signature does not match its extension. Upload rejected for security.",
        )

    target_dir = settings.upload_path / subdir
    target_dir.mkdir(parents=True, exist_ok=True)
    stored_name = f"{uuid.uuid4().hex}{ext}"
    full_path = (target_dir / stored_name).resolve()

    # Path traversal defense
    if not str(full_path).startswith(str(settings.upload_path.resolve())):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid upload path.")

    full_path.write_bytes(content)

    mime_map = {
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
        ".pdf": "application/pdf",
    }

    return {
        "original_filename": original_name,
        "stored_filename": stored_name,
        "storage_path": str(full_path),
        "mime_type": mime_map.get(ext, file.content_type or "application/octet-stream"),
        "file_size_bytes": len(content),
        "extension": ext,
    }
