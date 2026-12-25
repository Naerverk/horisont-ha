"""Talks to Kartverket's open services."""

from __future__ import annotations

import asyncio
import logging

from aiohttp import ClientError

from homeassistant.const import CONF_ELEVATION, CONF_LATITUDE, CONF_LONGITUDE
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .const import CONF_GROUND, CONF_HORIZON, CONF_PEAKS
from .coordinator import HorisontConfigEntry
from .terrain import Fetch, find_peaks

_LOGGER = logging.getLogger(__name__)


def fetcher(hass: HomeAssistant) -> Fetch:
    """Return a function that fetches JSON and tries again when the service is busy."""
    session = async_get_clientsession(hass)

    async def fetch(url: str) -> dict:
        for attempt in range(4):
            try:
                async with asyncio.timeout(20), session.get(url) as reply:
                    reply.raise_for_status()
                    return await reply.json()
            except (ClientError, TimeoutError):
                if attempt == 3:
                    raise
            await asyncio.sleep(0.5 * 2**attempt)
        raise TimeoutError

    return fetch


async def store_peaks(hass: HomeAssistant, entry: HorisontConfigEntry) -> None:
    """Find the names of the peaks once and keep them. Tries again at the next start if it fails."""
    d = entry.data
    try:
        peaks = await find_peaks(
            fetcher(hass), d[CONF_LATITUDE], d[CONF_LONGITUDE], d[CONF_GROUND] + d[CONF_ELEVATION], d[CONF_HORIZON]
        )
    except (ClientError, TimeoutError, KeyError, ValueError) as err:
        _LOGGER.warning("Could not get the names of the peaks for %s: %r", entry.title, err)
        return
    hass.config_entries.async_update_entry(entry, data={**entry.data, CONF_PEAKS: peaks})
