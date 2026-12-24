"""Pass bounded pixels to local OCR without writing an OCR input or output file."""
from io import BytesIO
import subprocess

from app.preprocessing.document import ocr_command


def verified_ocr():
    # Existing discovery checks pytesseract and English data. Also verify the binary.
    try:
        path = ocr_command()
        if path:
            check = subprocess.run([path, "--version"], stdin=subprocess.DEVNULL,
                                   capture_output=True, timeout=4, check=True)
            if b"tesseract " in (check.stdout + check.stderr).lower():
                return path
    except (OSError, subprocess.SubprocessError, ImportError):
        pass
    return None


def recognize(image, command):
    with image.convert("L") as gray, BytesIO() as buffer:
        gray.thumbnail((2000, 2000))
        gray.save(buffer, format="PNG")
        result = subprocess.run([command, "stdin", "stdout", "-l", "eng"],
                                input=buffer.getvalue(), stdout=subprocess.PIPE,
                                stderr=subprocess.DEVNULL, timeout=8, check=True)
    return result.stdout.decode("utf-8").strip()
