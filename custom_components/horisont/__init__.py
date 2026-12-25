"""horisont. - when the sun reaches your place, with the mountains counted in."""

from __future__ import annotations

from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.typing import ConfigType

from .card import async_setup_card
from .const import CONF_PEAKS, DOMAIN
from .coordinator import HorisontConfigEntry, HorisontCoordinator
from .kartverket import store_peaks

PLATFORMS = [Platform.BINARY_SENSOR, Platform.SENSOR]
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Make the dashboard card available."""
    await async_setup_card(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: HorisontConfigEntry) -> bool:
    """Set up one place."""
    coordinator = HorisontCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    if CONF_PEAKS not in entry.data:
        entry.async_create_background_task(hass, store_peaks(hass, entry), f"{DOMAIN}_peaks")
    return True


async def async_unload_entry(hass: HomeAssistant, entry: HorisontConfigEntry) -> bool:
    """Unload one place."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
