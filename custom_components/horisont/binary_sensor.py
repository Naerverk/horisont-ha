"""Direct sun, yes or no."""

from __future__ import annotations

from typing import Any

from homeassistant.components.binary_sensor import BinarySensorEntity, BinarySensorEntityDescription
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import HorisontConfigEntry
from .entity import HorisontEntity

DIRECT = BinarySensorEntityDescription(key="direct_sun", translation_key="direct_sun")


async def async_setup_entry(
    hass: HomeAssistant, entry: HorisontConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Add the sensor."""
    async_add_entities([DirectSun(entry.runtime_data, DIRECT)])


class DirectSun(HorisontEntity, BinarySensorEntity):
    """On when the sun is above the mountains. Clouds are not counted in."""

    @property
    def is_on(self) -> bool:
        """Tell if the sun is visible."""
        return self.coordinator.data.sunny

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Where the sun and the horizon are."""
        d = self.coordinator.data
        return {
            "azimuth": round(d.azimuth, 1),
            "sun_altitude": round(d.altitude, 1),
            "horizon_altitude": round(d.horizon, 1),
        }
