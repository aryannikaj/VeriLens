from io import BytesIO
import pytest
from PIL import Image
from app.core.config import settings
from app.core.exceptions import Problem
from app.preprocessing.image_preprocessing import decode


def stream(mode="RGB", fmt="PNG", **kwargs):
    out = BytesIO()
    with Image.new(mode,(80,40)) as im:
        im.save(out, fmt, **kwargs)
    out.seek(0)
    return out


@pytest.mark.parametrize("mode", ["L","RGB","RGBA","P"])
def test_rgb(mode):
    rgb, info = decode(stream(mode), 1)
    assert rgb.mode == "RGB" and info["color_mode"] == mode
    if mode == "RGBA":
        assert rgb.getpixel((0,0)) == (255,255,255)
    rgb.close()


def test_orientation():
    exif = Image.Exif()
    exif[274] = 6
    rgb, info = decode(stream(fmt="JPEG",exif=exif),1)
    assert rgb.size == (40,80) and info["exif_present"]
    assert not rgb.info
    rgb.close()


def test_reject(monkeypatch):
    for data in [stream(fmt="BMP"),BytesIO(stream().getvalue()[:40]),
                 stream(save_all=True,append_images=[Image.new("RGB",(80,40),"red")])]:
        with pytest.raises(Problem):
            decode(data,1)
    monkeypatch.setattr(settings,"max_image_pixels",100)
    with pytest.raises(Problem) as err:
        decode(stream(),1)
    assert err.value.status == 413
