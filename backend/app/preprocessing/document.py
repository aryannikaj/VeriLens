"""Bounded document extraction and local OCR orchestration."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from time import monotonic

from app.core.config import settings
from app.core.exceptions import Problem


def ocr_command():
    path = settings.tesseract_cmd or shutil.which("tesseract") or str(
        Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "Tesseract-OCR/tesseract.exe")
    try:
        import pytesseract
        check = subprocess.run([path, "--list-langs"], timeout=4, stdin=subprocess.DEVNULL,
                               stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        if check.returncode == 0 and b"eng" in check.stdout.splitlines():
            return path
    except (ImportError, OSError, subprocess.TimeoutExpired):
        pass
    return None


def extract(path, folder, deadline):
    command = ocr_command() if path.suffix == ".pdf" else None
    try:
        result = subprocess.run(
            [sys.executable, "-I", str(Path(__file__).with_name("document_worker.py")),
             str(path), str(folder), str(settings.max_document_pages), "1" if command else "0"],
            cwd=folder, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            timeout=25, shell=False)
    except subprocess.TimeoutExpired:
        raise Problem(422, "DOCUMENT_TIMEOUT", "Document extraction exceeded 25 seconds.") from None
    if result.returncode == 3:
        raise Problem(503, "PARSER_UNAVAILABLE", "Check the document libraries and parser memory limits.")
    output = folder / "extraction.json"
    if result.returncode or not output.exists() or output.stat().st_size > 2_000_000:
        raise Problem(422, "INVALID_DOCUMENT", "Unable to process document within safety limits.")
    data = json.loads(output.read_text(encoding="utf-8"))
    if "error" in data:
        raise Problem(422, "INVALID_DOCUMENT", data["error"])
    warnings = data["warnings"]
    data["ocr_pages"] = []
    values = []
    for page, (value, scan) in enumerate(data.pop("parts"), 1):
        if scan:
            image = folder / f"page{page}.png"
            if not command:
                note = "English OCR unavailable. Install Tesseract with eng data or set TESSERACT_CMD. Scans may be incomplete."
                if note not in warnings:
                    warnings.append(note)
            elif not image.exists() or monotonic() >= deadline:
                warnings.append(f"OCR skipped on page {page} due to processing limits.")
            else:
                import pytesseract
                pytesseract.pytesseract.tesseract_cmd = command
                try:
                    recognized = pytesseract.image_to_string(
                        str(image), lang="eng", timeout=max(.1, min(6, deadline - monotonic())))
                    data["ocr_pages"].append(page)
                    if len(recognized.strip()) > len(value.strip()):
                        value = recognized
                    if not recognized.strip():
                        warnings.append(f"OCR found no text on page {page}.")
                except (OSError, RuntimeError):
                    warnings.append(f"OCR failed or timed out on page {page}.")
        values.append(value)
    text = "\n".join(values)
    if len(text) > settings.max_text_characters:
        warnings.append(f"Text limited to the first {settings.max_text_characters:,} characters.")
        text = text[:settings.max_text_characters]
    data["text"] = text
    return data
