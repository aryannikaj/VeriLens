import json
import math
import numpy as np

from app.core.config import settings
from app.core.exceptions import Problem
from app.preprocessing import media


def source(path):
    return ["-v", "error", "-max_alloc", "67108864", "-protocol_whitelist", "file",
            "-threads", "2", "-probesize", "5000000", "-analyzeduration", "5000000",
            "-f", path.suffix[1:], "-i", str(path)]


def probe(path):
    media.executable("ffmpeg", "audio")
    raw = media.run("ffprobe", ["-select_streams", "a:0", "-show_entries",
                    "format=format_name,duration:stream=codec_name,channels,sample_rate",
                    "-of", "json", *source(path)], 8, "audio")
    try:
        data = json.loads(raw)
        stream = data["streams"][0]
        fmt = data["format"]
        seconds = float(fmt["duration"])
        if (not math.isfinite(seconds) or seconds <= 0 or not 1 <= stream["channels"] <= 8
                or not 1 <= int(stream["sample_rate"]) <= 192000):
            raise ValueError
        kind = path.suffix[1:]
        codec = stream["codec_name"]
        if fmt["format_name"] != kind or not (codec.startswith("pcm_") if kind == "wav" else codec == kind):
            raise Problem(415, "UNSUPPORTED_AUDIO", "Choose PCM WAV, MP3 or FLAC.")
    except (ValueError, KeyError, IndexError, TypeError):
        raise Problem(422, "INVALID_AUDIO", "Cannot verify the audio track or duration.") from None
    # MP3 headers can include encoder delay. Enforce the exact limit on decoded samples.
    if seconds > settings.max_audio_duration_seconds + (.15 if kind == "mp3" else 0):
        raise too_long()
    return seconds


def too_long():
    return Problem(422, "AUDIO_TOO_LONG", f"Maximum duration is {settings.max_audio_duration_seconds} seconds.")


def decode(path, rate, expected):
    limit = settings.max_audio_duration_seconds
    raw = media.run("ffmpeg", ["-nostdin", "-xerror", "-err_detect", "explode", *source(path),
                    "-map", "0:a:0", "-vn", "-sn", "-dn", "-ac", "1", "-ar", str(rate),
                    "-t", str(limit + 1), "-f", "f32le", "pipe:1"], 15, "audio")
    samples = np.frombuffer(raw, dtype="<f4")
    if len(samples) > rate * limit:
        raise too_long()
    if (not np.isfinite(samples).all() or len(samples) < 2.5 * rate
            or (path.suffix != ".mp3" and abs(len(samples) / rate - expected) > .05)):
        raise Problem(422, "UNUSABLE_AUDIO", "Choose an intact recording with at least 2.5 seconds of speech.")
    return samples


def segments(samples, rate):
    # Balanced non-overlapping windows keep the last section within the training range.
    chunks = np.array_split(samples, math.ceil(len(samples) / (13 * rate)))
    usable = [chunk for chunk in chunks if np.std(chunk, dtype=np.float64) >= .0001]
    if not usable:
        raise Problem(422, "SILENT_AUDIO", "Audio is silent or too quiet. Choose a clear speech recording.")
    return usable, len(chunks) - len(usable)
