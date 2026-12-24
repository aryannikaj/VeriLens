from pathlib import Path
from struct import unpack
from zipfile import BadZipFile, ZipFile


def is_docx(path: Path) -> bool:
    """Bound the central directory before ZipFile allocates its entries. No extraction."""
    size = path.stat().st_size
    if size < 22:
        return False
    with path.open("rb") as stream:
        stream.seek(-22, 2)
        tag, disk, start, count, total, length, offset, comment = unpack(
            "<4s4H2LH", stream.read(22))
        if (tag != b"PK\x05\x06" or disk or start or comment or count != total
                or total > 2048 or length > 512 * 1024 or offset + length != size - 22):
            return False
        if size >= 42:
            stream.seek(-42, 2)
            if stream.read(4) == b"PK\x06\x07":
                return False
    try:
        with ZipFile(path) as archive:
            entries = archive.infolist()
            names = set(archive.namelist())
            return (len(names) == len(entries) == total
                    and {"[Content_Types].xml", "word/document.xml"} <= names
                    and sum(i.file_size for i in entries) <= 100 * 1024 ** 2
                    and all(not i.flag_bits & 1 and ".." not in i.filename.split("/")
                            and not i.filename.startswith("/") and "\\" not in i.filename
                            for i in entries))
    except (BadZipFile, UnicodeError, NotImplementedError, ValueError):
        return False


def identify(path: Path) -> str | None:
    with path.open("rb") as stream:
        head = stream.read(4096)
    for prefix, kind in ((b"\xff\xd8\xff", "jpg"), (b"\x89PNG\r\n\x1a\n", "png"),
                         (b"fLaC", "flac"), (b"%PDF-", "pdf"), (b"ID3", "mp3")):
        if head.startswith(prefix):
            return kind
    if head.startswith(b"RIFF"):
        return {b"WEBP": "webp", b"WAVE": "wav"}.get(head[8:12])
    if head[4:8] == b"ftyp" and head[8:12] in {
        b"isom", b"iso2", b"iso4", b"iso5", b"iso6", b"mp41", b"mp42", b"avc1", b"M4V ", b"dash"
    }:
        return "mp4"
    if head.startswith(b"\x1aE\xdf\xa3") and b"webm" in head:
        return "webm"
    if len(head) >= 4 and head[0] == 255 and head[1] & 0xE6 == 0xE2:
        return "mp3"
    if head.startswith(b"PK\x03\x04") and is_docx(path):
        return "docx"
    return None
