"""Measures the horizon with Kartverket's open elevation data.

Pure Python without Home Assistant imports: the caller supplies a function that fetches JSON.
Only the horizon around one place is looked up, about 200 small requests, once.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
import math

EARTH = 6371008.8
EFFECTIVE = EARTH / 0.87  # refraction makes the earth look a little flatter
SERVICE = "https://ws.geonorge.no/hoydedata/v1/datakilder"
TERRAIN, SURFACE = "dtm1", "dom1"
BATCH, PARALLEL = 50, 8

Fetch = Callable[[str], Awaitable[dict]]
Point = tuple[float, float]


class NoCoverage(Exception):
    """Kartverket has no elevation here."""


def destination(lat: float, lon: float, azimuth: float, distance: float) -> Point:
    """Point at a distance in metres along an azimuth."""
    p, c, a = math.radians(lat), distance / EARTH, math.radians(azimuth)
    s = math.sin(p) * math.cos(c) + math.cos(p) * math.sin(c) * math.cos(a)
    return (
        math.degrees(math.asin(s)),
        lon + math.degrees(math.atan2(math.sin(a) * math.sin(c) * math.cos(p), math.cos(c) - math.sin(p) * s)),
    )


async def measure(
    fetch: Fetch,
    lat: float,
    lon: float,
    height: float,
    surface: bool = False,
    progress: Callable[[float], None] | None = None,
) -> tuple[float, list[int]]:
    """Return ground elevation and the horizon in hundredths of a degree for every degree."""
    distances = []
    d = 15.0
    while d < 65000:
        distances.append(d)
        d *= 1.3
    close = []
    d = 2.0
    while surface and d < 400:
        close.append(d)
        d += max(1.0, d * 0.03)
    total = 120 * len(distances) + 9000 + 180 * len(close)
    done = 0
    limit = asyncio.Semaphore(PARALLEL)

    async def heights(points: list[Point], source: str = TERRAIN) -> list[float | None]:
        async def part(some: list[Point]) -> list[float | None]:
            nonlocal done
            where = ",".join(f"[{q[1]:.7f},{q[0]:.7f}]" for q in some)
            async with limit:
                reply = await fetch(f"{SERVICE}/{source}/punkt?koordsys=4258&geojson=false&punkter=[{where}]")
            done += len(some)
            if progress:
                progress(min(0.99, done / total))
            return [None if q.get("z") is None else max(0.0, q["z"]) for q in reply["punkter"]]

        parts = await asyncio.gather(*(part(points[i : i + BATCH]) for i in range(0, len(points), BATCH)))
        return [z for some in parts for z in some]

    # At the water's edge the elevation is often missing. Land close by is good enough.
    around = [destination(lat, lon, a, r) for r in (300, 1000) for a in range(0, 360, 45)]
    ground, *near_land = await heights([(lat, lon), *around])
    if ground is None:
        if all(z is None for z in near_land):
            raise NoCoverage
        ground = 0.0
    eye = ground + height

    def angle(z: float | None, distance: float) -> float:
        if z is None:
            return -90.0
        return math.degrees(math.atan((z - eye - distance * distance / (2 * EFFECTIVE)) / distance))

    # First every third degree, at growing distances.
    count = len(distances)
    coarse = await heights([destination(lat, lon, i * 3, d) for i in range(120) for d in distances])
    seen = [[angle(coarse[i * count + j], d) for j, d in enumerate(distances)] for i in range(120)]

    # Then every degree, close to where the neighbouring directions have their horizon.
    cast: list[tuple[int, float]] = []
    for k in range(360):
        at: set[int] = set()
        for i in {k // 3, -(-k // 3) % 120}:
            at.update(sorted(range(count), key=lambda j: -seen[i][j])[:2])
        cast += [(k, distances[j] * f) for j in sorted(at) for f in (0.8, 0.87, 0.94, 1, 1.07, 1.15, 1.23)]
    line = [-90.0] * 360
    for (k, d), z in zip(cast, await heights([destination(lat, lon, k, d) for k, d in cast]), strict=True):
        line[k] = max(line[k], angle(z, d))
    for i in range(120):
        line[i * 3] = max(line[i * 3], *seen[i])

    # Houses and trees within 400 metres, from the surface model.
    if close:
        found = await heights([destination(lat, lon, i * 2, d) for i in range(180) for d in close], SURFACE)
        n = len(close)
        tops = [max(angle(found[i * n + j], d) for j, d in enumerate(close)) for i in range(180)]
        for k in range(360):
            line[k] = max(line[k], (tops[k // 2] + tops[-(-k // 2) % 180]) / 2)

    if progress:
        progress(1.0)
    return round(ground, 1), [round(a * 100) for a in line]
