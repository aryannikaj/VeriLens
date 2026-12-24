from typing import BinaryIO

from PIL import Image, ImageOps

from app.core.config import settings
from app.core.exceptions import Problem


def decode(stream: BinaryIO, size: int, expected: str | None = None):
    """Verify the container, then force the decoder to read all pixels."""
    try:
        with Image.open(stream, formats=["JPEG", "PNG", "WEBP"]) as probe:
            fmt = probe.format
            if expected and fmt != {"jpg": "JPEG", "jpeg": "JPEG"}.get(expected, expected.upper()):
                raise Problem(415, "FORMAT_MISMATCH", "Unexpected image format.")
            if probe.width * probe.height > settings.max_image_pixels or max(probe.size) > 32768:
                raise Problem(413, "IMAGE_TOO_LARGE", "Image exceeds the decoded dimension limit.")
            if getattr(probe, "is_animated", False):
                raise Problem(415, "ANIMATION", "Please select a still image.")
            probe.verify()
        stream.seek(0)
        with Image.open(stream, formats=[fmt]) as source:
            source.load()
            mode = source.mode
            exif = bool(source.info.get("exif"))
            ImageOps.exif_transpose(source, in_place=True)
            if source.has_transparency_data:
                with source.convert("RGBA") as rgba:
                    rgb = Image.new("RGB", source.size, "white")
                    rgb.paste(rgba, mask=rgba.getchannel("A"))
            else:
                rgb = source.convert("RGB")
            rgb.info.clear()
            return rgb, dict(width=rgb.width, height=rgb.height, color_mode=mode,
                             format=fmt, size_bytes=size, exif_present=exif)
    except Image.DecompressionBombError:
        raise Problem(413, "IMAGE_TOO_LARGE", "Image exceeds safe decoding limits.") from None
    except (OSError, ValueError, SyntaxError, EOFError, IndexError, OverflowError):
        raise Problem(400, "INVALID_IMAGE", "Cannot decode this image. Choose an intact JPG, PNG or WebP.") from None


def preprocess(image: Image.Image, bundle):
    import torch
    pixels = bundle.processor(images=image, return_tensors="pt").pixel_values
    config = bundle.model.config
    size = getattr(config, "vision_config", config).image_size
    if pixels.shape != (1, 3, size, size) or not torch.isfinite(pixels).all():
        raise ValueError("Invalid input tensor")
    return pixels.to(device=bundle.device, dtype=bundle.model.dtype)
