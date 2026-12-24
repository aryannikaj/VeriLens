"""Single-use, isolated document parser. No model, network or database access needed."""
import json
import math
import os
from pathlib import Path
import sys
from io import BytesIO
from zipfile import ZipFile, ZIP_DEFLATED, ZIP_STORED

MIB = 1024**2
MAX_TEXT = 50000
MAX_IMAGES = 5


def memory_limit():
    # Constrain native decompression and rasterization as well as Python allocations.
    if os.name == "nt":
        import ctypes as c
        from ctypes import wintypes as w
        class Basic(c.Structure):
            _fields_ = [("times", c.c_longlong * 2), ("flags", w.DWORD),
                        ("minimum", c.c_size_t), ("maximum", c.c_size_t),
                        ("active", w.DWORD), ("affinity", c.c_size_t),
                        ("priority", w.DWORD), ("schedule", w.DWORD)]
        class Limits(c.Structure):
            _fields_ = [("basic", Basic), ("io", c.c_ulonglong * 6),
                        ("process", c.c_size_t), ("rest", c.c_size_t * 3)]
        kernel = c.WinDLL("kernel32", use_last_error=True)
        kernel.CreateJobObjectW.restype = w.HANDLE
        job = w.HANDLE(kernel.CreateJobObjectW(None, None))
        limits = Limits()
        limits.basic.flags = 0x100
        limits.process = 768 * MIB
        if not (job and kernel.SetInformationJobObject(job, 9, c.byref(limits), c.sizeof(limits))
                and kernel.AssignProcessToJobObject(job, w.HANDLE(-1))):
            raise RuntimeError("Cannot constrain document parser")
    else:
        import resource
        resource.setrlimit(resource.RLIMIT_AS, (1024 * MIB, 1024 * MIB))


class Rejected(Exception):
    pass


class Extraction:
    def __init__(self, folder):
        self.folder = folder
        self.data = dict(pages=None, parts=[], images=[], candidates=0, metadata={}, warnings=[], issues=[])
        self.remaining = MAX_TEXT

    def warn(self, message):
        if message not in self.data["warnings"]:
            self.data["warnings"].append(message)

    def text(self, value, scan=False):
        if len(value) > self.remaining:
            self.warn("Text extraction stopped at 50,000 characters.")
        value = value[:self.remaining]
        self.remaining -= len(value)
        self.data["parts"].append([value, scan])

    def image(self, read, page=None):
        from PIL import Image, ImageOps
        self.data["candidates"] += 1
        if len(self.data["images"]) >= MAX_IMAGES or self.data["candidates"] > 20:
            self.warn("Image coverage limited to five eligible images from the first 20 candidates.")
            return
        try:
            raw = read()
            if not raw or len(raw) > 10 * MIB:
                raise ValueError
            with Image.open(BytesIO(raw), formats=["PNG", "JPEG", "WEBP", "BMP", "TIFF"]) as source:
                if (source.width * source.height > 8_000_000 or min(source.size) < 32
                        or max(source.size) > 16384 or getattr(source, "is_animated", False)):
                    raise ValueError
                source.load()
                ImageOps.exif_transpose(source, in_place=True)
                source.thumbnail((1280, 1280))
                with source.convert("RGB") as rgb:
                    rgb.info.clear()
                    rgb.save(self.folder / f"image{len(self.data['images'])}.png")
                self.data["images"].append(page)
        except Exception:
            self.warn("Skipped unsupported, damaged, tiny or oversized embedded images.")

    def pdf(self, path, limit, ocr):
        import pymupdf as pdf
        with path.open("rb") as source:
            source.seek(max(0, path.stat().st_size - 2048))
            if b"%%EOF" not in source.read():
                raise Rejected("Missing PDF end marker.")
        with pdf.open(path) as doc:
            if not doc.is_pdf or doc.needs_pass or doc.is_encrypted or (doc.metadata or {}).get("encryption"):
                raise Rejected("Encrypted or invalid PDF.")
            if doc.is_repaired or not doc.page_count:
                raise Rejected("Damaged or empty PDF.")
            if doc.page_count > limit:
                raise Rejected(f"PDF exceeds the {limit}-page limit.")
            if doc.xref_length() > 50000:
                raise Rejected("PDF object limit exceeded.")
            self.data["pages"] = doc.page_count
            meta = doc.metadata or {}
            self.data["metadata"] = {k: (meta.get(k) or "")[:160] for k in
                                     ("author", "producer", "creator", "creationDate", "modDate")}
            seen = set()
            for number, page in enumerate(doc, 1):
                text = page.get_text("text", sort=True)
                scan = sum(c.isalnum() for c in text) < 30
                if scan and ocr and self.remaining:
                    rect = page.rect
                    if not (0 < rect.width <= 14400 and 0 < rect.height <= 14400):
                        raise Rejected("Invalid PDF page dimensions.")
                    scale = min(2.5, 2400/max(rect.width, rect.height),
                                math.sqrt(3_900_000 / (rect.width * rect.height)))
                    pix = page.get_pixmap(matrix=pdf.Matrix(scale, scale), colorspace=pdf.csGRAY,
                                          alpha=False, annots=False)
                    if pix.width * pix.height > 4_000_000:
                        raise Rejected("PDF rendering limit exceeded.")
                    pix.save(self.folder / f"page{number}.png")
                    del pix
                self.text(text, scan)
                for item in page.get_images():
                    xref, width, height = item[0], item[2], item[3]
                    if xref in seen:
                        continue
                    seen.add(xref)
                    if len(seen) > 2000:
                        raise Rejected("Too many PDF image objects.")
                    if not xref or not 0 < width * height <= 8_000_000:
                        self.data["candidates"] += 1
                        self.warn("Skipped PDF image outside decoding limits.")
                        continue
                    self.image(lambda: doc.extract_image(xref)["image"], number)
            if doc.is_repaired:
                raise Rejected("Damaged PDF structure.")

    def docx(self, path):
        from defusedxml.ElementTree import fromstring
        from xml.etree.ElementTree import tostring
        from docx.oxml import parse_xml
        from docx.oxml.ns import qn
        from docx.text.paragraph import Paragraph

        # The outer validation has bounded the ZIP directory. Never follow package
        # relationships or give python-docx the original untrusted archive.
        with ZipFile(path) as archive:
            entries = archive.infolist()
            if len(entries) > 1024 or sum(e.file_size for e in entries) > 40 * MIB:
                raise Rejected("DOCX expansion limit exceeded.")
            roots = {}
            for e in entries:
                name = e.filename
                if (e.compress_type not in (ZIP_STORED, ZIP_DEFLATED) or e.flag_bits & 1
                        or e.file_size > 10 * MIB or e.file_size > 200 * max(1, e.compress_size)):
                    raise Rejected("Unsafe or encrypted DOCX archive.")
                if name.lower().endswith("vbaproject.bin"):
                    raise Rejected("Macro-enabled documents are unsupported.")
                data = archive.read(e)  # bounded, with CRC verification
                if name.lower().endswith((".xml", ".rels")):
                    if len(data) > 5 * MIB:
                        raise Rejected("DOCX XML limit exceeded.")
                    root = fromstring(data, forbid_dtd=True, forbid_entities=True, forbid_external=True)
                    if name in ("[Content_Types].xml", "word/document.xml", "_rels/.rels",
                                "docProps/core.xml", "docProps/app.xml", "word/_rels/document.xml.rels"):
                        roots[name] = root
                    if name.endswith(".rels") and any(r.get("TargetMode") == "External" for r in root):
                        self.warn("External relationships were ignored.")
                elif name.startswith("word/media/") and not e.is_dir():
                    self.image(lambda: data)
            import posixpath
            for rel in roots.get("word/_rels/document.xml.rels", []):
                if rel.get("Type", "").endswith("/image") and rel.get("TargetMode") != "External":
                    target = posixpath.normpath(posixpath.join("word", rel.get("Target", ""))).lstrip("/")
                    if target not in archive.NameToInfo:
                        self.data["issues"].append("An internal image relationship has no matching package entry.")
                        self.warn("Some referenced images could not be extracted.")
                        break
            main = roots["word/document.xml"]
            content = "application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"
            if (main.tag != qn("w:document") or main.find(qn("w:body")) is None
                    or not any(r.get("PartName") == "/word/document.xml" and r.get("ContentType") == content
                               for r in roots["[Content_Types].xml"])
                    or not any(r.get("Type", "").endswith("/officeDocument")
                               and r.get("Target", "").lstrip("/") == "word/document.xml"
                               and r.get("TargetMode") != "External" for r in roots["_rels/.rels"])):
                raise Rejected("Invalid DOCX main document.")
            # Parse only a sanitized XML tree. Body paragraphs include table cells in document order.
            body = parse_xml(tostring(main, encoding="utf-8")).body
            values = []
            used = 0
            for p in body.iter(qn("w:p")):
                value = Paragraph(p, None).text
                values.append(value)
                used += len(value) + 1
                if used > MAX_TEXT:
                    self.warn("DOCX text reached the extraction limit.")
                    break
            self.text("\n".join(values))
            keys = {"creator": "author", "lastModifiedBy": "editor", "created": "creationDate",
                    "modified": "modDate", "Application": "producer"}
            for part in ("docProps/core.xml", "docProps/app.xml"):
                for node in roots.get(part, []):
                    key = keys.get(node.tag.split("}")[-1])
                    if key:
                        self.data["metadata"][key] = (node.text or "")[:160]


if __name__ == "__main__":
    path, folder = map(Path, sys.argv[1:3])
    try:
        memory_limit()
    except Exception:
        sys.exit(3)
    try:
        worker = Extraction(folder)
        if path.suffix == ".pdf":
            worker.pdf(path, int(sys.argv[3]), sys.argv[4] == "1")
        else:
            worker.docx(path)
        output = worker.data
    except Rejected as exc:
        output = {"error": str(exc)}
    except ImportError:
        sys.exit(3)
    except Exception:
        output = {"error": "Invalid, unsafe or damaged document."}
    (folder / "extraction.json").write_text(json.dumps(output), encoding="utf-8")
