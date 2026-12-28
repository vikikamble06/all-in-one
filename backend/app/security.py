"""Security utilities: file validation (extension, MIME, magic bytes), path safety, auth, optional ClamAV."""

import hashlib
import re
import secrets
import socket
import struct
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Dict, Optional, Set, Tuple

import bcrypt
import jwt
from fastapi import Depends, HTTPException, Request, UploadFile, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db

settings = get_settings()
bearer_scheme = HTTPBearer(auto_error=False)

# Magic byte signatures for supported formats
FILE_SIGNATURES: Dict[str, Tuple[bytes, ...]] = {
    ".pdf": (b"%PDF-",),
    ".png": (b"\x89PNG\r\n\x1a\n",),
    ".jpg": (b"\xff\xd8\xff",),
    ".jpeg": (b"\xff\xd8\xff",),
    ".gif": (b"GIF87a", b"GIF89a"),
    ".bmp": (b"BM",),
    ".tif": (b"II*\x00", b"MM\x00*"),
    ".tiff": (b"II*\x00", b"MM\x00*"),
    ".webp": (b"RIFF",),
    ".docx": (b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08"),
    ".xlsx": (b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08"),
    ".pptx": (b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08"),
    ".doc": (b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1",),
    ".xls": (b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1",),
    ".ppt": (b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1",),
}

ALLOWED_MIME_BY_EXT: Dict[str, Set[str]] = {
    ".pdf": {"application/pdf", "application/x-pdf", "application/octet-stream"},
    ".jpg": {"image/jpeg", "image/jpg", "image/pjpeg", "application/octet-stream"},
    ".jpeg": {"image/jpeg", "image/jpg", "image/pjpeg", "application/octet-stream"},
    ".png": {"image/png", "image/x-png", "application/octet-stream"},
    ".webp": {"image/webp", "application/octet-stream"},
    ".bmp": {"image/bmp", "image/x-ms-bmp", "application/octet-stream"},
    ".tif": {"image/tiff", "application/octet-stream"},
    ".tiff": {"image/tiff", "application/octet-stream"},
    ".gif": {"image/gif", "application/octet-stream"},
    ".doc": {"application/msword", "application/octet-stream"},
    ".docx": {
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "application/zip",
        "application/octet-stream",
    },
    ".xls": {"application/vnd.ms-excel", "application/octet-stream"},
    ".xlsx": {
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "application/zip",
        "application/octet-stream",
    },
    ".ppt": {"application/vnd.ms-powerpoint", "application/octet-stream"},
    ".pptx": {
        "application/vnd.openxmlformats-officedocument.presentationml.presentation",
        "application/zip",
        "application/octet-stream",
    },
    ".html": {"text/html", "application/xhtml+xml", "text/plain", "application/octet-stream"},
    ".htm": {"text/html", "application/xhtml+xml", "text/plain", "application/octet-stream"},
    ".txt": {"text/plain", "application/octet-stream"},
    ".md": {"text/markdown", "text/plain", "application/octet-stream"},
}

PDF_EXTENSIONS = {".pdf"}
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff", ".gif"}
OFFICE_EXTENSIONS = {".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx"}
ALL_CONVERT_TO_PDF_EXTENSIONS = IMAGE_EXTENSIONS | OFFICE_EXTENSIONS | {".html", ".htm", ".txt"}


def sanitize_filename(name: str, fallback: str = "document") -> str:
    """Strip path traversal components and unsafe characters from user filenames."""
    base = Path(name or fallback).name
    base = re.sub(r"[^\w.\- ()]", "_", base).strip(" .")
    if not base:
        base = fallback
    return base[:180]


def generate_server_filename(extension: str) -> str:
    ext = extension.lower() if extension.startswith(".") else f".{extension.lower()}"
    return f"{secrets.token_hex(16)}{ext}"


def safe_resolve_within(base_dir: Path, relative_path: str) -> Path:
    """Prevent path traversal outside base_dir."""
    base = base_dir.resolve()
    target = (base / relative_path).resolve()
    if base not in target.parents and target != base:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid file path detected.",
        )
    return target


def validate_magic_bytes(ext: str, header: bytes) -> bool:
    ext = ext.lower()
    if ext in {".html", ".htm", ".txt", ".md"}:
        # Ensure it does not contain null bytes typical of disguised binaries
        return b"\x00" not in header[:512]
    sigs = FILE_SIGNATURES.get(ext)
    if not sigs:
        return False
    if ext == ".webp":
        return header.startswith(b"RIFF") and b"WEBP" in header[8:16]
    if ext == ".pdf":
        # Allow minor leading whitespace per PDF spec practice
        return b"%PDF-" in header[:1024]
    return any(header.startswith(sig) for sig in sigs)


def scan_with_clamav(file_path: Path) -> None:
    """Scan uploaded file with ClamAV daemon if CLAMAV_HOST is configured."""
    if not settings.clamav_host:
        return
    try:
        with socket.create_connection((settings.clamav_host, settings.clamav_port), timeout=10) as sock:
            sock.sendall(b"zINSTREAM\0")
            with open(file_path, "rb") as f:
                while True:
                    chunk = f.read(65536)
                    if not chunk:
                        break
                    sock.sendall(struct.pack("!L", len(chunk)) + chunk)
            sock.sendall(struct.pack("!L", 0))
            response = sock.recv(4096).decode("utf-8", errors="ignore")
            if "FOUND" in response:
                file_path.unlink(missing_ok=True)
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Uploaded file failed security malware scan.",
                )
    except HTTPException:
        raise
    except Exception:
        # Do not expose internal scanner details; log silently in production
        return


async def stream_validate_and_save_upload(
    upload: UploadFile,
    dest_dir: Path,
    allowed_extensions: Set[str],
    max_bytes: Optional[int] = None,
) -> Dict:
    """Stream an upload to disk while enforcing size, extension, MIME, and magic bytes."""
    max_size = max_bytes or settings.max_upload_size_bytes
    original_name = sanitize_filename(upload.filename or "upload.bin")
    ext = Path(original_name).suffix.lower()

    if not ext or ext not in {e.lower() for e in allowed_extensions}:
        allowed_list = ", ".join(sorted(allowed_extensions))
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file format '{ext or 'unknown'}'. Allowed: {allowed_list}",
        )

    mime = (upload.content_type or "application/octet-stream").lower().split(";")[0].strip()
    allowed_mimes = ALLOWED_MIME_BY_EXT.get(ext, set())
    if allowed_mimes and mime not in allowed_mimes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid MIME type '{mime}' for extension '{ext}'.",
        )

    dest_dir.mkdir(parents=True, exist_ok=True)
    stored_name = generate_server_filename(ext)
    dest_path = safe_resolve_within(dest_dir, stored_name)

    hasher = hashlib.sha256()
    total_size = 0
    header = b""
    chunk_size = 1024 * 256  # 256 KB streaming chunks

    try:
        with open(dest_path, "wb") as out_f:
            while True:
                chunk = await upload.read(chunk_size)
                if not chunk:
                    break
                total_size += len(chunk)
                if total_size > max_size:
                    raise HTTPException(
                        status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                        detail=f"File exceeds maximum allowed size of {settings.max_upload_size_mb} MB.",
                    )
                if len(header) < 2048:
                    header += chunk[: 2048 - len(header)]
                hasher.update(chunk)
                out_f.write(chunk)
    except HTTPException:
        dest_path.unlink(missing_ok=True)
        raise
    except Exception as exc:
        dest_path.unlink(missing_ok=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to receive uploaded file: {type(exc).__name__}",
        )

    if total_size == 0:
        dest_path.unlink(missing_ok=True)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"File '{original_name}' is empty.",
        )

    if not validate_magic_bytes(ext, header):
        dest_path.unlink(missing_ok=True)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"File '{original_name}' signature does not match '{ext}' format. The file may be corrupted or mislabeled.",
        )

    scan_with_clamav(dest_path)

    return {
        "original_filename": original_name,
        "stored_filename": stored_name,
        "path": dest_path,
        "mime_type": mime,
        "extension": ext,
        "size_bytes": total_size,
        "sha256": hasher.hexdigest(),
    }


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except Exception:
        return False


def create_access_token(user_id: str, email: str) -> str:
    expire = datetime.now(timezone.utc) + timedelta(minutes=settings.access_token_expire_minutes)
    payload = {"sub": user_id, "email": email, "exp": expire}
    return jwt.encode(payload, settings.secret_key, algorithm="HS256")


def get_optional_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db),
):
    if not credentials:
        return None
    from app.models import User

    try:
        payload = jwt.decode(credentials.credentials, settings.secret_key, algorithms=["HS256"])
        user_id = payload.get("sub")
        if not user_id:
            return None
        return db.query(User).filter(User.id == user_id, User.is_active.is_(True)).first()
    except jwt.PyJWTError:
        return None


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db),
):
    if not credentials:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required.")
    user = get_optional_user(credentials, db)
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired token.")
    return user


def get_session_token(request: Request) -> Optional[str]:
    token = request.headers.get("X-Session-Token")
    if token and re.fullmatch(r"[A-Za-z0-9\-_]{8,64}", token):
        return token
    return None

