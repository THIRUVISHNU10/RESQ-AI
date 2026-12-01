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
    """Validates uploaded filename extension against the allowed media whitelist."""
    ext = Path(filename or "").suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file format '{ext}'. Allowed: JPG, JPEG, PNG, MP4, AVI.",
        )
    return ext


def detect_media_type(ext: str) -> str:
    """Maps validated file extension to canonical media category."""
    if ext in ALLOWED_IMAGE_EXTENSIONS:
        return "image"
    if ext in ALLOWED_VIDEO_EXTENSIONS:
        return "video"
    return "data"


def verify_magic_bytes(header: bytes, ext: str) -> None:
    """Rejects spoofed extensions by verifying leading binary file signatures."""
    if ext in {".jpg", ".jpeg"}:
        if not header.startswith(b"\xff\xd8\xff"):
            raise HTTPException(status_code=400, detail="Invalid JPEG file signature.")
    elif ext == ".png":
        if not header.startswith(b"\x89PNG\r\n\x1a\n"):
            raise HTTPException(status_code=400, detail="Invalid PNG file signature.")
    elif ext == ".mp4":
        if len(header) < 12 or b"ftyp" not in header[:16]:
            raise HTTPException(status_code=400, detail="Invalid MP4 container signature.")
    elif ext == ".avi":
        if len(header) < 12 or not (header.startswith(b"RIFF") and header[8:12] == b"AVI "):
            raise HTTPException(status_code=400, detail="Invalid AVI container signature.")


def is_safe_subpath(candidate: Path, root: Path) -> bool:
    """Guards against path-traversal outside allowed storage directories."""
    try:
        return candidate.resolve().is_relative_to(root.resolve())
    except Exception:
        return False


async def save_upload_file_safely(
    upload: UploadFile, mission_id: int, max_mb: int | None = None
) -> Tuple[str, Path, int, str]:
    """Validates extension, binary signature, and byte limit; writes with UUID filename."""
    ext = sanitize_extension(upload.filename or "")
    media_type = detect_media_type(ext)
    max_bytes = (max_mb or settings.MAX_UPLOAD_MB) * 1024 * 1024

    safe_stem = re.sub(r"[^a-zA-Z0-9_-]", "_", Path(upload.filename or "asset").stem)[:40]
    stored_filename = f"m{mission_id}_{safe_stem}_{uuid.uuid4().hex[:10]}{ext}"
    mission_dir = settings.UPLOAD_DIR / f"mission_{mission_id}"
    mission_dir.mkdir(parents=True, exist_ok=True)
    dest = (mission_dir / stored_filename).resolve()
    if not is_safe_subpath(dest, settings.UPLOAD_DIR):
        raise HTTPException(status_code=400, detail="Invalid upload destination path.")

    total_bytes = 0
    chunk_size = 1024 * 1024  # 1 MB chunks for bounded RAM usage
    first_chunk = True
    with open(dest, "wb") as fh:
        while True:
            chunk = await upload.read(chunk_size)
            if not chunk:
                break
            if first_chunk:
                first_chunk = False
                try:
                    verify_magic_bytes(chunk[:32], ext)
                except HTTPException:
                    fh.close()
                    if dest.exists():
                        os.remove(dest)
                    raise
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

    if total_bytes == 0:
        if dest.exists():
            os.remove(dest)
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")

    return stored_filename, dest, total_bytes, media_type


def path_to_media_url(path: str | Path | None) -> str | None:
    """Converts local upload/output path to /media/... URL served by FastAPI."""
    if not path:
        return None
    p = Path(path).resolve()
    uploads_root = settings.UPLOAD_DIR.resolve()
    outputs_root = settings.OUTPUT_DIR.resolve()
    if is_safe_subpath(p, uploads_root):
        return f"/media/uploads/{p.relative_to(uploads_root).as_posix()}"
    if is_safe_subpath(p, outputs_root):
        return f"/media/outputs/{p.relative_to(outputs_root).as_posix()}"
    return None
