"""Validate uploaded knowledge files and keep them on disk.

The stored file name is generated from the company and document IDs, so a
client file name can never choose a path. The client file name is kept only as
display metadata.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from uuid import UUID

from app.services.errors import StorageError, ValidationError

ALLOWED_FILES: dict[str, str] = {
    ".pdf": "application/pdf",
    ".txt": "text/plain",
}
_OCTET_STREAM = "application/octet-stream"


@dataclass(frozen=True)
class ValidatedUpload:
    """A file that passed the type, size and content checks."""

    extension: str
    content_type: str
    original_filename: str


def sanitize_filename(filename: str | None) -> str:
    """Return a display name that cannot contain a directory or control bytes."""
    name = PurePosixPath((filename or "").replace("\\", "/")).name
    name = "".join(character for character in name if character.isprintable())
    name = name.strip().strip(".")
    if not name:
        return "document"
    return name[:255]


def validate_upload(
    *,
    filename: str | None,
    content_type: str | None,
    data: bytes,
    max_size: int,
) -> ValidatedUpload:
    """Check the extension, declared type, size and signature of a file."""
    original_filename = sanitize_filename(filename)
    extension = PurePosixPath(original_filename).suffix.lower()
    if extension not in ALLOWED_FILES:
        raise ValidationError("Only PDF and TXT files are supported.")
    if not data:
        raise ValidationError("The file is empty.")
    if len(data) > max_size:
        raise ValidationError(f"The file must not be larger than {max_size} bytes.")

    if extension == ".pdf" and not data.startswith(b"%PDF-"):
        raise ValidationError("The file is not a valid PDF.")
    if extension == ".txt" and b"\x00" in data:
        raise ValidationError("The file is not a valid text file.")

    declared = (content_type or "").split(";")[0].strip().lower()
    expected = ALLOWED_FILES[extension]
    if declared and declared not in (expected, _OCTET_STREAM):
        raise ValidationError("The file type does not match its extension.")

    return ValidatedUpload(
        extension=extension,
        content_type=expected,
        original_filename=original_filename,
    )


def save_upload(
    storage_dir: str | Path,
    *,
    company_id: UUID,
    document_id: UUID,
    extension: str,
    data: bytes,
) -> str:
    """Write the file under a generated path and return its relative path."""
    relative = Path(str(company_id)) / f"{document_id}{extension}"
    target = Path(storage_dir) / relative
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as handle:
            handle.write(data)
    except OSError as exc:
        try:
            target.unlink(missing_ok=True)
        except OSError:
            pass
        raise StorageError("The uploaded file could not be saved.") from exc
    return relative.as_posix()


def remove_stored_file(storage_dir: str | Path, relative_path: str | None) -> None:
    """Delete a stored file, but never a path outside the storage root."""
    if not relative_path:
        return
    root = Path(storage_dir).resolve()
    target = (root / relative_path).resolve()
    if target == root or root not in target.parents:
        return
    try:
        target.unlink(missing_ok=True)
    except OSError as exc:
        raise StorageError("The stored file could not be removed.") from exc
