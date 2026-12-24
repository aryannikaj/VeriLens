from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path
from typing import Iterator
from uuid import uuid4

from fastapi import UploadFile

from app.core.config import settings
from app.core.constants import CHUNK, MIB
from app.core.exceptions import Problem
from app.core.logging_config import logger
from app.schemas.common import Module
from app.schemas.upload import FileReport
from app.utils.file_signatures import identify
from app.utils.file_utils import metadata


@contextmanager
def temporary_path(extension: str, request_id: str) -> Iterator[Path]:
    path = settings.upload_directory / f"{uuid4()}.{extension}"
    path.touch(exist_ok=False)
    try:
        yield path
    finally:
        try:
            path.unlink()
        except OSError:
            logger.error("%s temporary cleanup failed", request_id)
            raise


def validate_file(upload: UploadFile, module: Module, request_id: str) -> FileReport:
    with validated_path(upload, module, request_id) as (report, _):
        return report


@contextmanager
def validated_path(upload: UploadFile, module: Module, request_id: str) -> Iterator[tuple[FileReport, Path]]:
    """The sync route runs disk I/O on FastAPI's worker thread."""
    ext, expected = metadata(upload.filename, upload.content_type, module)
    size = 0
    digest = sha256()
    with temporary_path(ext, request_id) as path:
        with path.open("wb") as dest:
            while chunk := upload.file.read(CHUNK):
                size += len(chunk)
                if size > (module.max_size_mb or 0) * MIB:
                    raise Problem(413, "FILE_TOO_LARGE", "File exceeds the module size limit.",
                                  max_size_mb=module.max_size_mb)
                digest.update(chunk)
                dest.write(chunk)
        if not size:
            raise Problem(400, "EMPTY_FILE", "The file is empty.")
        kind = identify(path)
        if kind != expected:
            raise Problem(415, "SIGNATURE_MISMATCH", "File signature does not match the format.")
        checks = dict.fromkeys(("file_present", "extension", "file_size", "file_signature"), "passed")
        checks.update(dict.fromkeys(module.pending_checks, "pending"))
        yield FileReport(
            filename=upload.filename, modality=module.id, extension=ext, size_bytes=size,
            declared_content_type=upload.content_type, identified_format=kind,
            sha256=digest.hexdigest(), checks=checks,
            configured_max_duration_seconds=module.max_duration_seconds,
            duration_validation="pending" if module.max_duration_seconds else None,
            configured_max_pages=module.max_pages,
            page_note="Page count depends on rendering." if ext == "docx" else None,
        ), path
