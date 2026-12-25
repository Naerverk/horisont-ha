"""Serves the dashboard card and the data it draws."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import voluptuous as vol

from homeassistant.auth.permissions.const import POLICY_READ
from homeassistant.components import websocket_api
from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import config_validation as cv, entity_registry as er
from homeassistant.loader import async_get_integration

from .const import CARD, CONF_PEAKS, DOMAIN


async def async_setup_card(hass: HomeAssistant) -> None:
    """Load the card on every dashboard, so nobody has to add it as a resource."""
    url = f"/{DOMAIN}/{CARD}"
    await hass.http.async_register_static_paths(
        [StaticPathConfig(url, str(Path(__file__).parent / "frontend" / CARD), False)]
    )
    integration = await async_get_integration(hass, DOMAIN)
    add_extra_js_url(hass, f"{url}?v={integration.version}")
    websocket_api.async_register_command(hass, ws_card)


@websocket_api.websocket_command({vol.Required("type"): "horisont/card", vol.Required("entity_id"): cv.entity_id})
@callback
def ws_card(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """Send the horizon, today's path and the numbers for the place an entity belongs to."""
    entity_id = msg["entity_id"]
    allowed = connection.user.permissions.check_entity(entity_id, POLICY_READ)
    known = er.async_get(hass).async_get(entity_id) if allowed else None
    entry = hass.config_entries.async_get_entry(known.config_entry_id) if known and known.config_entry_id else None
    if entry is None or entry.domain != DOMAIN or entry.state is not ConfigEntryState.LOADED:
        connection.send_error(msg["id"], websocket_api.ERR_NOT_FOUND, "No horisont place for this entity")
        return
    result = {"name": entry.title, "peaks": entry.data.get(CONF_PEAKS, []), **entry.runtime_data.card()}
    connection.send_result(msg["id"], result)
