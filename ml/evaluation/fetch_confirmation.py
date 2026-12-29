"""Fresh confirmation after fixing the disagreement rule. Never used for fitting."""

import json
from concurrent.futures import ThreadPoolExecutor

from fetch_openfake import CACHE, fetch, select

if __name__ == "__main__":
    original = {x["id"] for x in json.loads((CACHE / "test.json").read_text())}
    items = [(r, url) for r, url in select("test", 80) if r["id"] not in original]
    if len(items) != 64:
        raise ValueError("Unexpected confirmation count")
    with ThreadPoolExecutor(6) as pool:
        rows = list(pool.map(fetch, items))
    (CACHE / "confirm.json").write_text(json.dumps(rows, indent=2))
    print("Downloaded", len(rows))
