"""Where the sun is, and when it is visible above a measured horizon.

Pure Python without Home Assistant imports. The formulas match web/js/sun.js in Naerverk/horisont.
"""

from __future__ import annotations

from dataclasses import dataclass
import math

SUN_RADIUS = 0.267
STEP = 120.0  # seconds between samples; edges are then narrowed down to one second
DAY = 86400.0


def position(when: float, lat: float, lon: float) -> tuple[float, float]:
    """Return azimuth (0-360 from north) and apparent altitude in degrees at a Unix time."""
    n = when / DAY + 2440587.5 - 2451545
    g = math.radians(357.528 + 0.9856003 * n)
    ecl = math.radians(280.46 + 0.9856474 * n + 1.915 * math.sin(g) + 0.02 * math.sin(2 * g))
    tilt = math.radians(23.439 - 4e-7 * n)
    dec = math.asin(math.sin(tilt) * math.sin(ecl))
    ra = math.atan2(math.cos(tilt) * math.sin(ecl), math.cos(ecl))
    h = math.radians(math.fmod(280.46061837 + 360.98564736629 * n, 360) + lon) - ra
    p = math.radians(lat)
    alt = math.degrees(math.asin(math.sin(p) * math.sin(dec) + math.cos(p) * math.cos(dec) * math.cos(h)))
    az = math.atan2(
        -math.sin(h) * math.cos(dec),
        math.cos(p) * math.sin(dec) - math.sin(p) * math.cos(dec) * math.cos(h),
    )
    low = max(alt, -1.0)
    alt += 1.02 / math.tan(math.radians(low + 10.3 / (low + 5.11))) / 60
    return math.degrees(az) % 360, alt


@dataclass(frozen=True)
class Horizon:
    """A place and the altitude of its horizon, in hundredths of a degree for every degree."""

    lat: float
    lon: float
    line: tuple[int, ...]

    def altitude(self, azimuth: float) -> float:
        """Altitude of the horizon in a direction."""
        n = len(self.line)
        x = azimuth % 360 * n / 360
        i = int(x)
        t = x - i
        return (self.line[i % n] * (1 - t) + self.line[(i + 1) % n] * t) / 100

    def clearance(self, when: float) -> float:
        """How far the top of the sun is above the horizon. Negative when hidden."""
        az, alt = position(when, self.lat, self.lon)
        return alt + SUN_RADIUS - self.altitude(az)

    def sunny(self, when: float) -> bool:
        """Tell if any part of the sun is visible."""
        return self.clearance(when) > 0

    def _edge(self, a: float, b: float, state: bool) -> float:
        """Narrow down a change between a (in state) and b (not in state)."""
        while b - a > 1:
            c = (a + b) / 2
            if self.sunny(c) == state:
                a = c
            else:
                b = c
        return b

    def spans(self, start: float, end: float) -> list[tuple[float, float]]:
        """Periods with direct sun between two times."""
        out = []
        state, since, t = self.sunny(start), start, start
        while t < end:
            following = min(t + STEP, end)
            if self.sunny(following) != state:
                edge = self._edge(t, following, state)
                if state:
                    out.append((since, edge))
                state, since = not state, edge
            t = following
        if state:
            out.append((since, end))
        return out

    def path(self, start: float, end: float, step: float = 600) -> list[tuple[float, float, float]]:
        """Where the sun is between two times: time, azimuth and altitude."""
        out = []
        for i in range(int((end - start) // step) + 1):
            az, alt = position(start + i * step, self.lat, self.lon)
            out.append((start + i * step, round(az, 2), round(alt, 2)))
        return out

    def next_change(self, after: float, want: bool, days: int = 370) -> float | None:
        """Next time the sun appears (want=True) or disappears (want=False)."""
        state, t = self.sunny(after), after
        while t < after + days * DAY:
            now = self.sunny(t + STEP)
            if now != state:
                if now == want:
                    return self._edge(t, t + STEP, state)
                state = now
            t += STEP
        return None
