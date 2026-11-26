"""Secure file storage and upload validation utilities."""

import hashlib
import shutil
from pathlib import Path
from typing import Set, Tuple
from uuid import uuid4

from fastapi import UploadFile

from app.core.config import get_settings
from app.core.exceptions import ValidationError

ALLOWED_EXTENSIONS: Set[str] = {".mp3", ".wav", ".m4a", ".mp4", ".webm"}
ALLOWED_MIME_PREFIXES: Set[str] = {
    "audio/",
    "video/",
    "application/octet-stream",
}

# Magic byte signatures for extra safety (extension + header check where applicable)
AUDIO_VIDEO_MAGIC_SIGNATURES = {
    ".wav": [b"RIFF"],
    ".mp3": [b"ID3", b"\xff\xfb", b"\xff\xf3", b"\xff\xf2", b"\xff\xe3"],
    ".m4a": [b"ftyp"],  # at offset 4
    ".mp4": [b"ftyp"],  # at offset 4
    ".webm": [b"\x1a\x45\xdf\xa3"],  # EBML header
}


def validate_upload_file(upload_file: UploadFile) -> str:
    """Validate uploaded filename extension and content type. Returns normalized extension."""
    if not upload_file.filename:
        raise ValidationError("Uploaded file must have a valid filename.")

    ext = Path(upload_file.filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        allowed = ", ".join(sorted(e.lstrip(".").upper() for e in ALLOWED_EXTENSIONS))
        raise ValidationError(f"Unsupported file format '{ext}'. Allowed formats: {allowed}.")

    content_type = (upload_file.content_type or "").lower()
    if content_type and not any(content_type.startswith(p) for p in ALLOWED_MIME_PREFIXES):
        raise ValidationError(f"Unsupported MIME type '{content_type}'.")

    return ext


def _verify_file_magic(header: bytes, ext: str) -> bool:
    """Soft sanity check on magic bytes to catch obvious non-media files renamed to .wav/.mp3."""
    if len(header) < 8:
        return False
    if ext in (".m4a", ".mp4"):
        return b"ftyp" in header[:16]
    sigs = AUDIO_VIDEO_MAGIC_SIGNATURES.get(ext, [])
    if not sigs:
        return True
    return any(header.startswith(sig) for sig in sigs)


async def save_upload_file_securely(
    upload_file: UploadFile,
    meeting_id: str,
) -> Tuple[Path, str, int, str]:
    """
    Stream upload to a meeting-isolated directory with size enforcement and SHA-256 hashing.

    Returns:
        (saved_path, stored_filename, size_bytes, sha256_hex)
    """
    settings = get_settings()
    ext = validate_upload_file(upload_file)

    meeting_dir = settings.upload_path / meeting_id
    meeting_dir.mkdir(parents=True, exist_ok=True)

    stored_filename = f"raw_{uuid4().hex}{ext}"
    dest_path = (meeting_dir / stored_filename).resolve()

    # Path traversal guard
    if not str(dest_path).startswith(str(settings.upload_path)):
        raise ValidationError("Invalid storage path detected.")

    hasher = hashlib.sha256()
    total_bytes = 0
    max_bytes = settings.max_upload_size_bytes
    first_chunk = b""

    try:
        with open(dest_path, "wb") as out_f:
            while True:
                chunk = await upload_file.read(1024 * 1024)  # 1 MB chunks
                if not chunk:
                    break
                if not first_chunk:
                    first_chunk = chunk[:32]
                total_bytes += len(chunk)
                if total_bytes > max_bytes:
                    raise ValidationError(
                        f"File exceeds maximum allowed size of {settings.MAX_UPLOAD_SIZE_MB} MB."
                    )
                hasher.update(chunk)
                out_f.write(chunk)
    except Exception:
        if dest_path.exists():
            dest_path.unlink(missing_ok=True)
        raise

    if total_bytes == 0:
        dest_path.unlink(missing_ok=True)
        raise ValidationError("Uploaded file is empty.")

    if not _verify_file_magic(first_chunk, ext):
        dest_path.unlink(missing_ok=True)
        raise ValidationError(
            f"File content does not match expected {ext.upper().lstrip('.')} media signature."
        )

    return dest_path, stored_filename, total_bytes, hasher.hexdigest()


def delete_meeting_files(meeting_id: str) -> None:
    """Remove stored media files for a deleted meeting."""
    settings = get_settings()
    meeting_dir = (settings.upload_path / meeting_id).resolve()
    if str(meeting_dir).startswith(str(settings.upload_path)) and meeting_dir.exists():
        shutil.rmtree(meeting_dir, ignore_errors=True)
