"""Fetch the exact public Wikimedia Commons thumbnails selected for the pilot."""

import json
from hashlib import sha256
from time import sleep
from urllib.parse import urlsplit

from fetch_openfake import CACHE, MANIFEST, request

HEADERS = {"User-Agent": "VeriLensAcademic/1.0 (https://github.com/aryannikaj/VeriLens)"}


def collect():
    CACHE.mkdir(exist_ok=True, parents=True)
    rows = [
        r for r in json.loads(MANIFEST.read_text(encoding="utf8")) if r["id"].startswith("commons-")
    ]
    ids = [str(int(r["id"].split("-")[1])) for r in rows]
    params = dict(
        action="query",
        format="json",
        pageids="|".join(ids),
        prop="imageinfo",
        iiprop="url|extmetadata|metadata",
        iiurlwidth=1280,
    )
    pages = request(
        "https://commons.wikimedia.org/w/api.php", params=params, headers=HEADERS
    ).json()["query"]["pages"]
    for row, page_id in zip(rows, ids):
        item = pages[page_id]["imageinfo"][0]
        camera = [x["value"] for x in item["metadata"] if x["name"] == "Model"]
        if (
            camera != [row["source"].removeprefix("Google ")]
            or item["extmetadata"]["LicenseShortName"]["value"] != row["license"]
        ):
            raise ValueError(f"Source metadata changed for {page_id}")
        url = item["thumburl"]
        parts = urlsplit(url)
        if parts.scheme != "https" or parts.hostname not in (
            "thumb.wikimedia.org",
            "upload.wikimedia.org",
        ):
            raise ValueError("Unexpected Wikimedia source")
        path = CACHE / row["id"]
        if path.exists():
            data = path.read_bytes()
        else:
            sleep(0.5)
            with request(url, headers=HEADERS, stream=True) as response:
                data = response.raw.read(10 * 1024**2 + 1, decode_content=True)
        if sha256(data).hexdigest() != row["sha256"]:
            raise ValueError(f"Thumbnail changed for {page_id}")
        if not path.exists():
            path.write_bytes(data)
    (CACHE / "phones.json").write_text(json.dumps(rows, indent=2))
    print("Verified", len(rows), "phone images")


if __name__ == "__main__":
    collect()
