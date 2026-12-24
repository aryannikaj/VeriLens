from pathlib import Path
import re

from app.core.constants import MIMES
from app.core.exceptions import Problem
from app.schemas.common import Module


def metadata(name: str | None, content_type: str | None, module: Module) -> tuple[str, str]:
    if (not name or len(name) > 255 or name != name.strip()
            or re.search(r'[/\\:\x00-\x1f\x7f]', name) or name.startswith(".")):
        raise Problem(400, "INVALID_FILENAME", "Use a plain filename without path components.")
    ext = Path(name).suffix[1:].lower()
    if ext not in module.supported_formats:
        raise Problem(415, "UNSUPPORTED_FILE_TYPE", "Unsupported file extension.",
                      allowed_formats=module.supported_formats)
    expected = "jpg" if ext == "jpeg" else ext
    mime = (content_type or "").partition(";")[0].strip().lower()
    if mime not in MIMES[expected] | {"", "application/octet-stream"}:
        raise Problem(415, "MIME_MISMATCH", "Declared media type conflicts with the extension.")
    return ext, expected
