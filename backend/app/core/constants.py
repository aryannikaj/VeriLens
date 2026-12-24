MIB = 1024 ** 2
CHUNK = 64 * 1024
MIMES = {
    "jpg": {"image/jpeg", "image/jpg", "image/pjpeg"},
    "png": {"image/png", "image/x-png"},
    "webp": {"image/webp"},
    "mp4": {"video/mp4", "application/mp4", "video/x-m4v"},
    "webm": {"video/webm"},
    "wav": {"audio/wav", "audio/wave", "audio/x-wav", "audio/vnd.wave"},
    "flac": {"audio/flac", "audio/x-flac"},
    "mp3": {"audio/mpeg", "audio/mp3", "audio/x-mp3"},
    "pdf": {"application/pdf", "application/x-pdf"},
    "docx": {"application/vnd.openxmlformats-officedocument.wordprocessingml.document",
             "application/zip", "application/x-zip-compressed"},
}
