"""Tests in a real Home Assistant. Skipped when it is not installed."""

import json
from pathlib import Path
from unittest.mock import patch

import pytest

pytest.importorskip("homeassistant")
from homeassistant.config_entries import SOURCE_USER  # noqa: E402
from homeassistant.data_entry_flow import FlowResultType  # noqa: E402
from pytest_homeassistant_custom_component.common import MockConfigEntry  # noqa: E402

SITE = json.loads((Path(__file__).parent / "gjevilvasshytta.json").read_text())
PEAKS = [{"name": "Storhornet", "elevation": 1580, "azimuth": 190.8, "altitude": 8.62}]
PLACE = {"latitude": SITE["lat"], "longitude": SITE["lon"]}


@pytest.fixture(autouse=True)
def allow_custom(enable_custom_integrations):
    """Let Home Assistant load the integration."""


async def test_setup_from_the_form(hass):
    async def measured(*_args):
        return 711.0, SITE["line"]

    async def peaks(*_args):
        return PEAKS

    with (
        patch("custom_components.horisont.config_flow.measure", measured),
        patch("custom_components.horisont.kartverket.find_peaks", peaks),
    ):
        flow = await hass.config_entries.flow.async_init("horisont", context={"source": SOURCE_USER})
        assert flow["type"] is FlowResultType.FORM
        flow = await hass.config_entries.flow.async_configure(
            flow["flow_id"], {"name": "Hytta", "location": PLACE, "elevation": 2, "surface": False}
        )
        await hass.async_block_till_done()
        if flow["type"] is FlowResultType.SHOW_PROGRESS:
            flow = await hass.config_entries.flow.async_configure(flow["flow_id"])
        await hass.async_block_till_done(wait_background_tasks=True)
    assert flow["type"] is FlowResultType.CREATE_ENTRY
    assert flow["title"] == "Hytta" and len(flow["data"]["horizon"]) == 360
    # The names of the peaks arrive after the place is set up.
    assert flow["result"].data["peaks"] == PEAKS


async def test_entities(hass):
    data = {**PLACE, "elevation": 2, "surface": False, "ground": 711.0, "horizon": SITE["line"], "peaks": PEAKS}
    entry = MockConfigEntry(domain="horisont", title="Hytta", data=data)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get("binary_sensor.hytta_direct_sun").state in ("on", "off")
    assert len(hass.states.async_entity_ids("sensor")) == 6
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_card(hass, hass_ws_client, hass_client):
    data = {**PLACE, "elevation": 2, "surface": False, "ground": 711.0, "horizon": SITE["line"], "peaks": PEAKS}
    entry = MockConfigEntry(domain="horisont", title="Hytta", data=data)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    page = await (await hass_client()).get("/horisont/horisont-card.js")
    assert page.status == 200 and "horisont-card" in await page.text()

    ws = await hass_ws_client(hass)
    await ws.send_json_auto_id({"type": "horisont/card", "entity_id": "binary_sensor.hytta_direct_sun"})
    answer = await ws.receive_json()
    assert answer["success"]
    card = answer["result"]
    assert card["name"] == "Hytta" and len(card["horizon"]) == 360 and len(card["path"]) > 130
    assert card["peaks"] == PEAKS
    assert not {"latitude", "longitude", "lat", "lon"} & card.keys()

    await ws.send_json_auto_id({"type": "horisont/card", "entity_id": "sun.sun"})
    assert not (await ws.receive_json())["success"]
