"""Bounded local demux and sampling. Never use the client's filename as a path."""
import json
import math
from app.core.config import settings
from app.core.exceptions import Problem
from app.preprocessing.media import executable, run, LIMITS


def source(path):
    # Force a local container reader, excluding playlist and network demuxers.
    return [*LIMITS, "-f", "mov" if path.suffix.lower() == ".mp4" else "matroska", "-i", str(path)]


def probe(path):
    data = run("ffprobe", ["-select_streams", "V:0", "-show_entries",
                           "format=duration:stream=width,height,duration,codec_name",
                           "-of", "json", *source(path)], 8)
    try:
        info = json.loads(data)
        stream = info["streams"][0]
        duration = float(info["format"]["duration"])
        track = float(stream.get("duration", duration))
        if not all(math.isfinite(t) and t > 0 for t in (duration, track)):
            raise ValueError
        if not 0 < stream["width"] * stream["height"] <= 8847360:
            raise ValueError
    except (KeyError, IndexError, ValueError, TypeError):
        raise Problem(422, "INVALID_VIDEO", "Missing video track, invalid dimensions or unknown duration.") from None
    if max(duration, track) > settings.max_video_duration_seconds:
        raise Problem(422, "VIDEO_TOO_LONG", f"Maximum duration is {settings.max_video_duration_seconds} seconds.")
    allowed = {"vp8", "vp9", "av1"}
    if path.suffix.lower() == ".mp4":
        allowed.update(("h264", "hevc", "mpeg4"))
    if stream.get("codec_name") not in allowed:
        raise Problem(415, "UNSUPPORTED_CODEC", "Try H.264 MP4 or VP9 WebM.")
    return duration, track


def extract(path, directory, seconds):
    # Keep the first presentation timestamp in each equal time bin. No fps resampling.
    count = settings.video_max_frames
    bucket = f"floor(t*{count}/{seconds:.9f})"
    previous = bucket.replace("t*", "prev_selected_t*")
    filters = (f"setpts=PTS-STARTPTS,select='isnan(prev_selected_t)+gt({bucket},{previous})',"
               "scale='min(1280,iw)':'min(1280,ih)':force_original_aspect_ratio=decrease")
    run("ffmpeg", ["-nostdin", "-xerror", "-filter_threads", "1", *source(path),
                   "-map", "0:V:0", "-an", "-sn", "-dn", "-vf", filters,
                   "-fps_mode", "passthrough", "-enc_time_base", "1:1000000",
                   "-frames:v", str(count), "-threads", "1", "-pix_fmt", "rgb24",
                   "-frame_pts", "1", "-f", "image2", str(directory / "%d.png")], 30)
    frames = sorted((int(p.stem) / 1_000_000, p) for p in directory.glob("*.png"))
    # Allow small VFR container/PTS discrepancies without exceeding the upload limit.
    latest = min(settings.max_video_duration_seconds, seconds + 0.1)
    if not frames or len(frames) > count or frames[-1][0] > latest:
        raise Problem(422, "INVALID_VIDEO", "No usable video timeline could be decoded.")
    return frames
