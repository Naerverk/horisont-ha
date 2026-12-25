"""Tests that run without Home Assistant."""

import asyncio
from datetime import datetime
import importlib.util
import json
import math
from pathlib import Path
import re
import sys
from zoneinfo import ZoneInfo

ROOT = Path(__file__).parent.parent / "custom_components" / "horisont"


def load(name):
    spec = importlib.util.spec_from_file_location(f"plain_{name}", ROOT / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


solar, terrain = load("solar"), load("terrain")
SITE = json.loads((Path(__file__).parent / "gjevilvasshytta.json").read_text())
HOME = solar.Horizon(SITE["lat"], SITE["lon"], tuple(SITE["line"]))
OSLO = ZoneInfo("Europe/Oslo")


def test_position_matches_the_website():
    for when, azimuth, altitude in SITE["pos"]:
        az, alt = solar.position(when, SITE["lat"], SITE["lon"])
        assert abs(az - azimuth) < 1e-6 and abs(alt - altitude) < 1e-6


def test_days_match_the_website():
    for y, m, d, minutes, first, last in SITE["days"]:
        start = datetime(y, m, d, tzinfo=OSLO).timestamp()
        spans = HOME.spans(start, start + 86400)
        assert abs(sum(b - a for a, b in spans) / 60 - minutes) < 0.2
        assert abs((spans[0][0] - start) / 60 - first) < 0.1
        assert abs((spans[-1][1] - start) / 60 - last) < 0.1


def test_next_change():
    night = datetime(2026, 12, 25, 3, tzinfo=OSLO).timestamp()
    up = HOME.next_change(night, True)
    down = HOME.next_change(up + 5, False)
    assert not HOME.sunny(up - 5) and HOME.sunny(up + 5)
    assert up < down and not HOME.sunny(down + 5)
    walled = solar.Horizon(SITE["lat"], SITE["lon"], (1000,) * 360)
    back = datetime.fromtimestamp(walled.next_change(night, True), OSLO)
    assert back.month == 1  # hidden all through Christmas behind a 10 degree wall
    assert solar.Horizon(SITE["lat"], SITE["lon"], (8900,) * 360).next_change(night, True) is None


def service(shape):
    calls = []

    async def fetch(url):
        calls.append(url)
        source = re.search(r"datakilder/(\w+)/", url)[1]
        return {"punkter": [{"z": shape(source, x, y)} for x, y in json.loads(url.split("punkter=")[1])]}

    return fetch, calls


def north_east(lon, lat):
    k = math.pi / 180 * terrain.EARTH
    return (lat - 62) * k, (lon - 9) * k * math.cos(math.radians(62))


def test_measure_finds_a_wall_and_houses():
    def shape(source, lon, lat):
        north, east = north_east(lon, lat)
        if source == "dom1" and -25 < north < -15 and abs(east) < 10:
            return 110.0
        return 1100.0 if 4000 < east < 6000 else 100.0

    fetch, calls = service(shape)
    seen = []
    ground, line = asyncio.run(terrain.measure(fetch, 62, 9, 2, False, seen.append))
    assert ground == 100 and len(line) == 360 and len(calls) < 300
    # The nearest edge of the wall is 4 km away; samples are close to it, not exactly on it.
    assert 12.0 < line[90] / 100 < 14.1
    assert line[270] < 5 and line[180] < 5
    assert seen == sorted(seen) and seen[-1] == 1

    _, line = asyncio.run(terrain.measure(service(shape)[0], 62, 9, 2, True))
    assert 25 < line[180] / 100 < 29  # 8 m above the eye, 15 m away
    assert line[270] < 5


def test_edge_of_the_data():
    def shore(source, lon, lat):
        return 100.0 if north_east(lon, lat)[0] > 50 else None

    assert asyncio.run(terrain.measure(service(shore)[0], 62, 9, 2))[0] == 0
    try:
        asyncio.run(terrain.measure(service(lambda *_: None)[0], 62, 9, 2))
    except terrain.NoCoverage:
        return
    raise AssertionError("should refuse places without data")


def test_path_covers_the_day():
    start = datetime(2026, 12, 25, tzinfo=OSLO).timestamp()
    path = HOME.path(start, start + solar.DAY)
    assert len(path) == 145 and path[0][0] == start and path[-1][0] == start + solar.DAY
    assert 175 < max(path, key=lambda p: p[2])[1] < 185


def test_peaks_that_can_be_seen():
    def place(number, name, east, kind="Fjell"):
        lat, lon = terrain.destination(62, 9, 90 if east > 0 else 270, abs(east))
        return {
            "stedsnummer": number,
            "navneobjekttype": kind,
            "stedsnavn": [{"skrivemåte": "Gammelt navn", "navnestatus": "sidenavn"},
                          {"skrivemåte": name, "navnestatus": "hovednavn"}],
            "representasjonspunkt": {"nord": lat, "øst": lon},
        }

    async def fetch(url):
        if "stedsnavn" in url:
            return {"navn": [place(1, "Storfjellet", 5000), place(2, "Bakfjellet", 9000), place(3, "Vika", -3000, "Vik")]}
        points = json.loads(url.split("punkter=")[1])
        return {"punkter": [{"z": 1100.0 if abs(north_east(*p)[1]) > 4900 else 100.0} for p in points]}

    line = [0] * 360
    line[89:92] = [1080] * 3
    peaks = asyncio.run(terrain.find_peaks(fetch, 62, 9, 102, line))
    assert [p["name"] for p in peaks] == ["Storfjellet"]
    assert peaks[0]["elevation"] == 1100 and abs(peaks[0]["azimuth"] - 90) < 0.1 and 11 < peaks[0]["altitude"] < 11.5
