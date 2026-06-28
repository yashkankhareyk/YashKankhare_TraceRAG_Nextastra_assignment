from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from pathlib import Path

from fastapi import UploadFile

from ..core.config import Settings
from ..core.errors import AppError

ALLOWED_EXTENSIONS = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".txt": "text/plain",
    ".md": "text/markdown",
    ".csv": "text/csv",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
}


@dataclass
class StoredUpload:
    display_name: str
    stored_name: str
    path: Path
    mime_type: str
    size: int
    checksum: str


def safe_display_name(name: str | None) -> str:
    raw = Path(name or "upload").name
    cleaned = re.sub(r"[^\w.\- ()]+", "_", raw, flags=re.UNICODE).strip(" .")
    return cleaned[:180] or "upload"


def _validate_signature(extension: str, head: bytes) -> None:
    signatures = {
        ".pdf": b"%PDF",
        ".png": b"\x89PNG",
        ".jpg": b"\xff\xd8\xff",
        ".jpeg": b"\xff\xd8\xff",
        ".docx": b"PK",
        ".xlsx": b"PK",
    }
    expected = signatures.get(extension)
    if expected and not head.startswith(expected):
        raise AppError(
            "FILE_TYPE_MISMATCH",
            f"The content does not match the {extension} file extension.",
        )


async def save_upload(
    upload: UploadFile, document_id: str, settings: Settings
) -> StoredUpload:
    display_name = safe_display_name(upload.filename)
    extension = Path(display_name).suffix.lower()
    if extension not in ALLOWED_EXTENSIONS:
        raise AppError(
            "UNSUPPORTED_FILE",
            "Supported types: PDF, DOCX, TXT, MD, CSV, XLSX, PNG and JPEG.",
        )

    limit = settings.max_file_mb * 1024 * 1024
    digest = hashlib.sha256()
    stored_name = f"{document_id}{extension}"
    destination = (settings.uploads_dir / stored_name).resolve()
    if settings.uploads_dir not in destination.parents:
        raise AppError("UNSAFE_PATH", "The upload path is invalid.")

    size = 0
    head = b""
    try:
        with destination.open("wb") as stream:
            while chunk := await upload.read(1024 * 1024):
                if not head:
                    head = chunk[:16]
                    _validate_signature(extension, head)
                size += len(chunk)
                if size > limit:
                    raise AppError(
                        "FILE_TOO_LARGE",
                        f"Each file must be at most {settings.max_file_mb} MB.",
                        status_code=413,
                    )
                digest.update(chunk)
                stream.write(chunk)
    except Exception:
        destination.unlink(missing_ok=True)
        raise
    finally:
        await upload.close()

    return StoredUpload(
        display_name=display_name,
        stored_name=stored_name,
        path=destination,
        mime_type=ALLOWED_EXTENSIONS[extension],
        size=size,
        checksum=digest.hexdigest(),
    )

