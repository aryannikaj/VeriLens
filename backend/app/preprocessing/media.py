import shutil
import subprocess
from functools import lru_cache
from pathlib import Path

from app.core.config import ROOT, settings
from app.core.exceptions import Problem

SETUP = ("Install FFmpeg including ffprobe, add both to PATH and restart the API. "
         "Alternatively set FFMPEG_DIR in backend/.env to the extracted FFmpeg bin folder.")
LIMITS = ["-v", "error", "-max_alloc", "134217728", "-protocol_whitelist", "file",
          "-threads", "2", "-max_pixels", "8847360", "-probesize", "5000000",
          "-analyzeduration", "5000000"]


@lru_cache(maxsize=4)
def verify(path, modified):
    return subprocess.run([path, "-version"], timeout=4, stdin=subprocess.DEVNULL,
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0


def executable(name, kind="video"):
    path = shutil.which(name, path=str((ROOT / settings.ffmpeg_dir).resolve()) if settings.ffmpeg_dir else None)
    try:
        if path and verify(path, Path(path).stat().st_mtime_ns):
            return path
    except (OSError, subprocess.TimeoutExpired):
        pass
    raise Problem(503, f"{kind.upper()}_TOOLS_UNAVAILABLE", f"{name} unavailable. {SETUP}")


def run(name, args, timeout, kind="video"):
    try:
        result = subprocess.run([executable(name, kind), *args], shell=False, timeout=timeout,
                                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        raise Problem(422, f"{kind.upper()}_TIMEOUT", f"{kind.title()} processing timed out. Try a shorter clip.") from None
    except OSError:
        raise Problem(503, f"{kind.upper()}_TOOLS_UNAVAILABLE", SETUP) from None
    if result.returncode:
        raise Problem(422, f"INVALID_{kind.upper()}",
                      "Cannot decode this recording. Try WAV, MP3 or FLAC." if kind == "audio"
                      else "Cannot read this video. Try a valid MP4 or WebM.")
    return result.stdout


