import json
import mimetypes
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class FileTypeInfo:
    extension: str
    mime_type: str
    detected_format: str
    category: str
    is_text: bool
    signature_matched: bool
    extension_mismatch: bool


MAGIC_SIGNATURES: list[tuple[bytes, str, str, str, str]] = [
    (b"%PDF-", "pdf", "application/pdf", "PDF Document", "Documents"),
    (b"\x89PNG\r\n\x1a\n", "png", "image/png", "PNG Image", "Images"),
    (b"\xff\xd8\xff", "jpg", "image/jpeg", "JPEG Image", "Images"),
    (b"GIF87a", "gif", "image/gif", "GIF Image", "Images"),
    (b"GIF89a", "gif", "image/gif", "GIF Image", "Images"),
    (b"PK\x03\x04", "zip", "application/zip", "ZIP Archive", "Archives"),
    (b"\x1f\x8b\x08", "gz", "application/gzip", "GZIP Archive", "Archives"),
    (b"SQLite format 3\x00", "sqlite", "application/vnd.sqlite3", "SQLite Database", "Data"),
    (b"ID3", "mp3", "audio/mpeg", "MP3 Audio", "Audio"),
    (b"RIFF", "wav", "audio/wav", "RIFF Media", "Audio"),
]

EXTENSION_CATEGORY_MAP: dict[str, str] = {
    "pdf": "Documents",
    "doc": "Documents",
    "docx": "Documents",
    "txt": "Documents",
    "md": "Documents",
    "rtf": "Documents",
    "png": "Images",
    "jpg": "Images",
    "jpeg": "Images",
    "gif": "Images",
    "svg": "Images",
    "webp": "Images",
    "zip": "Archives",
    "gz": "Archives",
    "tar": "Archives",
    "7z": "Archives",
    "rar": "Archives",
    "csv": "Data",
    "json": "Data",
    "xml": "Data",
    "yaml": "Data",
    "yml": "Data",
    "sqlite": "Data",
    "db": "Data",
    "py": "Code",
    "ts": "Code",
    "tsx": "Code",
    "js": "Code",
    "jsx": "Code",
    "html": "Code",
    "css": "Code",
    "mp3": "Audio",
    "wav": "Audio",
    "mp4": "Video",
    "mov": "Video",
}


def detect_file_type(file_path: Path) -> FileTypeInfo:
    extension = file_path.suffix.lower().lstrip(".")
    header = b""
    if file_path.is_file():
        with file_path.open("rb") as handle:
            header = handle.read(4096)

    for magic, expected_ext, mime_type, label, category in MAGIC_SIGNATURES:
        if header.startswith(magic):
            office_zip_extensions = {"docx", "xlsx", "pptx"}
            if expected_ext == "zip" and extension in office_zip_extensions:
                return FileTypeInfo(
                    extension=extension,
                    mime_type=mimetypes.guess_type(file_path.name)[0]
                    or "application/octet-stream",
                    detected_format=f"Office Open XML ({extension.upper()})",
                    category="Documents",
                    is_text=False,
                    signature_matched=True,
                    extension_mismatch=False,
                )
            mismatch = bool(
                extension
                and extension != expected_ext
                and not (expected_ext == "jpg" and extension == "jpeg")
            )
            return FileTypeInfo(
                extension=extension or expected_ext,
                mime_type=mime_type,
                detected_format=label,
                category=category,
                is_text=False,
                signature_matched=True,
                extension_mismatch=mismatch,
            )

    is_text = False
    detected_format = "Binary File"
    guessed_mime, _ = mimetypes.guess_type(file_path.name)
    mime_type = guessed_mime or "application/octet-stream"

    if header:
        try:
            decoded = header.decode("utf-8")
            is_text = True
            stripped = decoded.lstrip()
            if extension == "json" or (stripped.startswith("{") or stripped.startswith("[")):
                try:
                    full_text = file_path.read_text(encoding="utf-8")
                    json.loads(full_text)
                    detected_format = "JSON Data"
                    mime_type = "application/json"
                    return FileTypeInfo(
                        extension=extension or "json",
                        mime_type=mime_type,
                        detected_format=detected_format,
                        category="Data",
                        is_text=True,
                        signature_matched=True,
                        extension_mismatch=bool(extension and extension not in ("json", "txt")),
                    )
                except (UnicodeDecodeError, json.JSONDecodeError):
                    pass
            detected_format = (
                f"{extension.upper()} Text" if extension else "Plain Text"
            )
            if mime_type == "application/octet-stream":
                mime_type = "text/plain"
        except UnicodeDecodeError:
            is_text = False
    elif extension in ("txt", "md", "py", "ts", "js", "csv", "json", "html", "css", "yaml", "yml"):
        is_text = True
        detected_format = f"{extension.upper()} Text"
        mime_type = guessed_mime or "text/plain"

    category = EXTENSION_CATEGORY_MAP.get(
        extension, "Documents" if is_text else "Other"
    )
    return FileTypeInfo(
        extension=extension,
        mime_type=mime_type,
        detected_format=detected_format,
        category=category,
        is_text=is_text,
        signature_matched=False,
        extension_mismatch=False,
    )
