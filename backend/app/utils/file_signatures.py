from pathlib import Path


def identify(path: Path) -> str | None:
    with path.open("rb") as stream:
        head = stream.read(4096)
    for prefix, kind in ((b"\xff\xd8\xff", "jpg"), (b"\x89PNG\r\n\x1a\n", "png")):
        if head.startswith(prefix):
            return kind
    if head.startswith(b"RIFF"):
        return {b"WEBP": "webp"}.get(head[8:12])
    if head[4:8] == b"ftyp" and head[8:12] in {
        b"isom", b"iso2", b"iso4", b"iso5", b"iso6", b"mp41", b"mp42", b"avc1", b"M4V ", b"dash"
    }:
        return "mp4"
    if head.startswith(b"\x1aE\xdf\xa3") and b"webm" in head:
        return "webm"
    return None
