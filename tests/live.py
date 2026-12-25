"""Ask Kartverket for real, to notice if the services change. Not part of pytest."""

import asyncio
import json
from pathlib import Path
import sys
import urllib.request

sys.path.insert(0, "custom_components/horisont")
from terrain import find_peaks  # noqa: E402

SITE = json.loads((Path(__file__).parent / "gjevilvasshytta.json").read_text())
calls = 0


async def fetch(url):
    global calls
    calls += 1

    def load():
        return json.load(urllib.request.urlopen(url, timeout=30))

    for attempt in range(4):
        try:
            return await asyncio.to_thread(load)
        except OSError:
            if attempt == 3:
                raise
            await asyncio.sleep(2**attempt)


peaks = asyncio.run(find_peaks(fetch, SITE["lat"], SITE["lon"], 713, SITE["line"]))
print(calls, "calls")
for p in peaks:
    print(p)
assert {"Storhornet", "Blåhøa"} <= {p["name"] for p in peaks}
