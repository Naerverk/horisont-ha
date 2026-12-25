"""Measures the horizon with Kartverket's open elevation data.

Pure Python without Home Assistant imports: the caller supplies a function that fetches JSON.
Only the surroundings of one place are looked up, once: about 200 small requests for the horizon and 30 to 60
for the names of the peaks.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
import math

EARTH = 6371008.8
EFFECTIVE = EARTH / 0.87  # refraction makes the earth look a little flatter
NAMES = "https://ws.geonorge.no/stedsnavn/v1/punkt"
PEAKS = {"Fjell", "Topp", "Høyde", "Haug"}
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


async def find_peaks(fetch: Fetch, lat: float, lon: float, eye: float, line: list[int]) -> list[dict]:
    """Named peaks within 19 km that reach the horizon, the most important first."""
    limit = asyncio.Semaphore(4)

    async def ask(url: str) -> dict:
        async with limit:
            return await fetch(url)

    async def names(azimuth: float, distance: float) -> list[dict]:
        a, b = destination(lat, lon, azimuth, distance)
        where = f"nord={a:.5f}&ost={b:.5f}&koordsys=4258&radius=5000&utkoordsys=4258&treffPerSide=500"
        return (await ask(f"{NAMES}?{where}")).get("navn") or []

    async def heights(points: list[Point]) -> list[float]:
        async def part(some: list[Point]) -> list[float]:
            where = ",".join(f"[{q[1]:.6f},{q[0]:.6f}]" for q in some)
            reply = await ask(f"{SERVICE}/{TERRAIN}/punkt?koordsys=4258&geojson=false&punkter=[{where}]")
            return [q.get("z") or 0.0 for q in reply["punkter"]]

        parts = await asyncio.gather(*(part(points[i : i + BATCH]) for i in range(0, len(points), BATCH)))
        return [z for some in parts for z in some]

    def look(point: Point, z: float) -> tuple[float, float, float]:
        """Distance, azimuth and altitude of a point seen from the place."""
        p, q, d = math.radians(lat), math.radians(point[0]), math.radians(point[1] - lon)
        away = EARTH * math.acos(min(1.0, math.sin(p) * math.sin(q) + math.cos(p) * math.cos(q) * math.cos(d)))
        az = math.atan2(math.sin(d) * math.cos(q), math.cos(p) * math.sin(q) - math.sin(p) * math.cos(q) * math.cos(d))
        alt = math.atan2(z - eye - away * away / (2 * EFFECTIVE), away)
        return away, math.degrees(az) % 360, math.degrees(alt)

    def reaches(point: Point, z: float) -> bool:
        away, az, alt = look(point, z)
        i = int(az)
        edge = (line[i % 360] * (1 - az + i) + line[(i + 1) % 360] * (az - i)) / 100
        return away > 600 and alt > edge - 0.15

    spots = [(0, 0), *((a, 7500) for a in range(0, 360, 60)), *((a, 14000) for a in range(0, 360, 30))]
    found: dict[int, tuple[str, Point]] = {}
    for some in await asyncio.gather(*(names(*s) for s in spots)):
        for n in some:
            ways = n.get("stedsnavn") or []
            name = next((w for w in ways if w.get("navnestatus") == "hovednavn"), ways[0] if ways else None)
            if name and n.get("navneobjekttype") in PEAKS:
                at = n["representasjonspunkt"]
                found[n["stedsnummer"]] = (name["skrivemåte"], (at["nord"], at["øst"]))

    # The point of a name is seldom on the very top. Search around those that are close to being seen.
    places = list(found.values())
    middle = await heights([p for _, p in places])
    near = [(name, p, z) for (name, p), z in zip(places, middle, strict=True) if reaches(p, z + 100)]
    ring = [(1, 0), (-1, 0), (0, 1), (0, -1), (0.7, 0.7), (0.7, -0.7), (-0.7, 0.7), (-0.7, -0.7)]
    around = await heights(
        [
            (p[0] + y * 150 / 111200, p[1] + x * 150 / (111200 * math.cos(math.radians(p[0]))))
            for _, p, _ in near
            for x, y in ring
        ]
    )
    out = []
    for i, (name, p, z) in enumerate(near):
        top = max(z, *around[i * 8 : i * 8 + 8])
        if reaches(p, top):
            away, az, alt = look(p, top)
            out.append((alt + top / 400 - away / 15000, name, round(top), round(az, 2), round(alt, 2)))
    out.sort(reverse=True)
    return [{"name": n, "elevation": e, "azimuth": az, "altitude": alt} for _, n, e, az, alt in out[:60]]
