"""Common parts of the entities."""

from __future__ import annotations

from urllib.parse import quote

from homeassistant.const import CONF_ELEVATION, CONF_LATITUDE, CONF_LONGITUDE
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity import EntityDescription
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, SITE
from .coordinator import HorisontCoordinator


class HorisontEntity(CoordinatorEntity[HorisontCoordinator]):
    """An entity that belongs to a place."""

    _attr_has_entity_name = True
    _attr_attribution = "Høydedata og stedsnavn: © Kartverket (CC BY 4.0)"

    def __init__(self, coordinator: HorisontCoordinator, description: EntityDescription) -> None:
        """Set up identity and device."""
        super().__init__(coordinator)
        entry = coordinator.config_entry
        self.entity_description = description
        self._attr_unique_id = f"{entry.entry_id}_{description.key}"
        # The position is after #, so it stays in the browser when the link is opened.
        place = f"lat={entry.data[CONF_LATITUDE]:.5f}&lon={entry.data[CONF_LONGITUDE]:.5f}&h={entry.data[CONF_ELEVATION]:g}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            manufacturer="nærverk",
            model="horisont.",
            entry_type=DeviceEntryType.SERVICE,
            configuration_url=f"{SITE}#{place}&n={quote(entry.title)}",
        )
