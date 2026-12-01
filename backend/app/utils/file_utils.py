import os
import re
import uuid
from pathlib import Path
from typing import Tuple

from fastapi import HTTPException, UploadFile

from app.config import settings

ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png"}
ALLOWED_VIDEO_EXTENSIONS = {".mp4", ".avi"}
ALLOWED_EXTENSIONS = ALLOWED_IMAGE_EXTENSIONS | ALLOWED_VIDEO_EXTENSIONS


def sanitize_extension(filename: str) -> str:
    ext = Path(filename or "").suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file format '{ext}'. Allowed: JPG, JPEG, PNG, MP4, AVI.",
        )
    return ext


def detect_media_type(ext: str) -> str:
    if ext in ALLOWED_IMAGE_EXTENSIONS:
        return "image"
    if ext in ALLOWED_VIDEO_EXTENSIONS:
        return "video"
    return "data"


async def save_upload_file_safely(
    upload: UploadFile, mission_id: int, max_mb: int | None = None
) -> Tuple[str, Path, int, str]:
    """Validates extension & byte limit, generates UUID filename, and writes safely."""
    ext = sanitize_extension(upload.filename or "")
    media_type = detect_media_type(ext)
    max_bytes = (max_mb or settings.MAX_UPLOAD_MB) * 1024 * 1024

    safe_stem = re.sub(r"[^a-zA-Z0-9_-]", "_", Path(upload.filename or "asset").stem)[:40]
    stored_filename = f"m{mission_id}_{safe_stem}_{uuid.uuid4().hex[:10]}{ext}"
    mission_dir = settings.UPLOAD_DIR / f"mission_{mission_id}"
    mission_dir.mkdir(parents=True, exist_ok=True)
    dest = mission_dir / stored_filename

    total_bytes = 0
    chunk_size = 1024 * 1024  # 1 MB chunks to stay memory-safe
    with open(dest, "wb") as fh:
        while True:
            chunk = await upload.read(chunk_size)
            if not chunk:
                break
            total_bytes += len(chunk)
            if total_bytes > max_bytes:
                fh.close()
                if dest.exists():
                    os.remove(dest)
                raise HTTPException(
                    status_code=413,
                    detail=f"File exceeds {max_mb or settings.MAX_UPLOAD_MB} MB limit.",
                )
            fh.write(chunk)

    return stored_filename, dest, total_bytes, media_type


def path_to_media_url(path: str | Path | None) -> str | None:
    """Converts local upload/output path to /media/... URL served by FastAPI."""
    if not path:
        return None
    p = Path(path).resolve()
    uploads_root = settings.UPLOAD_DIR.resolve()
    outputs_root = settings.OUTPUT_DIR.resolve()
    try:
        rel = p.relative_to(uploads_root)
        return f"/media/uploads/{rel.as_posix()}"
    except ValueError:
        pass
    try:
        rel = p.relative_to(outputs_root)
        return f"/media/outputs/{rel.as_posix()}"
    except ValueError:
        return None
