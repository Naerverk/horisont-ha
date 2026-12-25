"""Keeps track of the sun for one place."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_LATITUDE, CONF_LONGITUDE
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from homeassistant.util import dt as dt_util

from .const import CONF_HORIZON, DOMAIN
from .solar import SUN_RADIUS, Horizon, position

_LOGGER = logging.getLogger(__name__)

type HorisontConfigEntry = ConfigEntry[HorisontCoordinator]


@dataclass(frozen=True)
class SunState:
    """The sun right now, and what comes next."""

    sunny: bool
    azimuth: float
    altitude: float
    horizon: float
    clearance: float
    today: timedelta
    first: datetime | None
    last: datetime | None
    appears: datetime | None
    disappears: datetime | None


class HorisontCoordinator(DataUpdateCoordinator[SunState]):
    """Calculates locally once a minute. Nothing is fetched."""

    config_entry: HorisontConfigEntry

    def __init__(self, hass: HomeAssistant, entry: HorisontConfigEntry) -> None:
        """Set up from the stored horizon."""
        super().__init__(hass, _LOGGER, config_entry=entry, name=DOMAIN, update_interval=timedelta(minutes=1))
        self.horizon = Horizon(entry.data[CONF_LATITUDE], entry.data[CONF_LONGITUDE], tuple(entry.data[CONF_HORIZON]))
        self._day: datetime | None = None
        self._spans: list[tuple[float, float]] = []
        self._next: dict[bool, float | None] = {}
        self._before = 0.0
        self._path: list[tuple[float, float, float]] = []

    async def _async_update_data(self) -> SunState:
        """Calculate in the executor, since a new day takes some work."""
        return await self.hass.async_add_executor_job(self._calculate, dt_util.utcnow(), dt_util.start_of_local_day())

    def _calculate(self, now: datetime, day: datetime) -> SunState:
        when = now.timestamp()
        if day != self._day:
            following = dt_util.start_of_local_day(day.date() + timedelta(days=1))
            self._spans = self.horizon.spans(day.timestamp(), following.timestamp())
            yesterday = dt_util.start_of_local_day(day.date() - timedelta(days=1))
            self._before = sum(b - a for a, b in self.horizon.spans(yesterday.timestamp(), day.timestamp()))
            self._path = self.horizon.path(day.timestamp(), following.timestamp())
            self._next = {}
            self._day = day
        for want in (True, False):
            if want not in self._next or ((at := self._next[want]) is not None and at <= when):
                self._next[want] = self.horizon.next_change(when, want)
        azimuth, altitude = position(when, self.horizon.lat, self.horizon.lon)
        edge = self.horizon.altitude(azimuth)
        clearance = altitude + SUN_RADIUS - edge
        return SunState(
            sunny=clearance > 0,
            azimuth=azimuth,
            altitude=altitude,
            horizon=edge,
            clearance=clearance,
            today=timedelta(seconds=sum(b - a for a, b in self._spans)),
            first=_time(self._spans[0][0]) if self._spans else None,
            last=_time(self._spans[-1][1]) if self._spans else None,
            appears=_time(self._next[True]),
            disappears=_time(self._next[False]),
        )

    def card(self) -> dict[str, Any]:
        """Everything the dashboard card draws. Times are Unix seconds. The position is left out."""
        now, today = self.data, self.data.today.total_seconds()
        return {
            "horizon": self.horizon.line,
            "path": self._path,
            "top": 90 - abs(self.horizon.lat) + 23.5,
            "south": self.horizon.lat >= 0,
            "sunny": now.sunny,
            "azimuth": round(now.azimuth, 2),
            "altitude": round(now.altitude, 2),
            "clearance": round(now.clearance, 2),
            "today": round(today),
            "change": round(today - self._before),
            "appears": now.appears and now.appears.timestamp(),
            "disappears": now.disappears and now.disappears.timestamp(),
        }


def _time(when: float | None) -> datetime | None:
    return None if when is None else dt_util.utc_from_timestamp(round(when))
