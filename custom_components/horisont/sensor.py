"""Times and amounts of direct sun."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import DEGREE, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import HorisontConfigEntry, SunState
from .entity import HorisontEntity


@dataclass(frozen=True, kw_only=True)
class HorisontSensorDescription(SensorEntityDescription):
    """A sensor and how to read it."""

    value: Callable[[SunState], datetime | float | None]


SENSORS = (
    HorisontSensorDescription(
        key="next_sun", translation_key="next_sun", device_class=SensorDeviceClass.TIMESTAMP, value=lambda s: s.appears
    ),
    HorisontSensorDescription(
        key="next_shade",
        translation_key="next_shade",
        device_class=SensorDeviceClass.TIMESTAMP,
        value=lambda s: s.disappears,
    ),
    HorisontSensorDescription(
        key="first_sun", translation_key="first_sun", device_class=SensorDeviceClass.TIMESTAMP, value=lambda s: s.first
    ),
    HorisontSensorDescription(
        key="last_sun", translation_key="last_sun", device_class=SensorDeviceClass.TIMESTAMP, value=lambda s: s.last
    ),
    HorisontSensorDescription(
        key="sun_today",
        translation_key="sun_today",
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.MINUTES,
        suggested_unit_of_measurement=UnitOfTime.HOURS,
        suggested_display_precision=1,
        value=lambda s: round(s.today.total_seconds() / 60),
    ),
    HorisontSensorDescription(
        key="clearance",
        translation_key="clearance",
        native_unit_of_measurement=DEGREE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        value=lambda s: round(s.clearance, 2),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant, entry: HorisontConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Add the sensors."""
    async_add_entities(HorisontSensor(entry.runtime_data, d) for d in SENSORS)


class HorisontSensor(HorisontEntity, SensorEntity):
    """One value from the calculation."""

    entity_description: HorisontSensorDescription

    @property
    def native_value(self) -> datetime | float | None:
        """Read the value."""
        return self.entity_description.value(self.coordinator.data)
