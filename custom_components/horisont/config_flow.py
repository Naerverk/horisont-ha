"""Choose a place and measure its horizon."""

from __future__ import annotations

import asyncio
from typing import Any

from aiohttp import ClientError
import voluptuous as vol

from homeassistant.config_entries import SOURCE_RECONFIGURE, ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_ELEVATION, CONF_LATITUDE, CONF_LOCATION, CONF_LONGITUDE, CONF_NAME
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    BooleanSelector,
    LocationSelector,
    LocationSelectorConfig,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    TextSelector,
)

from .const import CONF_GROUND, CONF_HORIZON, CONF_SURFACE, DOMAIN
from .terrain import NoCoverage, measure

SCHEMA = vol.Schema(
    {
        vol.Required(CONF_NAME): TextSelector(),
        vol.Required(CONF_LOCATION): LocationSelector(LocationSelectorConfig(radius=False)),
        vol.Required(CONF_ELEVATION): NumberSelector(
            NumberSelectorConfig(min=0, max=100, step=0.5, unit_of_measurement="m", mode=NumberSelectorMode.BOX)
        ),
        vol.Required(CONF_SURFACE): BooleanSelector(),
    }
)


class HorisontConfigFlow(ConfigFlow, domain=DOMAIN):
    """Set up one place at a time."""

    VERSION = 1

    def __init__(self) -> None:
        """Start empty."""
        self._input: dict[str, Any] = {}
        self._task: asyncio.Task[tuple[float, list[int]]] | None = None
        self._error: str | None = None

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Ask for the place."""
        if user_input is not None:
            return await self._start(user_input)
        home = self.hass.config
        self._input = self._input or {
            CONF_NAME: home.location_name,
            CONF_LOCATION: {CONF_LATITUDE: home.latitude, CONF_LONGITUDE: home.longitude},
            CONF_ELEVATION: 2,
            CONF_SURFACE: False,
        }
        return self._form("user")

    async def async_step_reconfigure(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Move the place, or measure again."""
        if user_input is not None:
            return await self._start(user_input)
        entry = self._get_reconfigure_entry()
        self._input = self._input or {
            CONF_NAME: entry.title,
            CONF_LOCATION: {k: entry.data[k] for k in (CONF_LATITUDE, CONF_LONGITUDE)},
            CONF_ELEVATION: entry.data[CONF_ELEVATION],
            CONF_SURFACE: entry.data[CONF_SURFACE],
        }
        return self._form("reconfigure")

    def _form(self, step: str) -> ConfigFlowResult:
        errors = {"base": self._error} if self._error else {}
        self._error = None
        return self.async_show_form(
            step_id=step, data_schema=self.add_suggested_values_to_schema(SCHEMA, self._input), errors=errors
        )

    async def _start(self, user_input: dict[str, Any]) -> ConfigFlowResult:
        self._input = user_input
        self._task = None
        return await self.async_step_measure()

    async def async_step_measure(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Measure while showing progress."""
        if self._task is None:
            self._task = self.hass.async_create_task(self._measure())
        if not self._task.done():
            return self.async_show_progress(
                step_id="measure", progress_action="measure", progress_task=self._task
            )
        try:
            self._task.result()
        except NoCoverage:
            self._error = "no_coverage"
        except (ClientError, TimeoutError, KeyError, ValueError):
            self._error = "cannot_connect"
        return self.async_show_progress_done(next_step_id="retry" if self._error else "finish")

    async def _measure(self) -> tuple[float, list[int]]:
        session = async_get_clientsession(self.hass)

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

        shown = 0.0

        def progress(part: float) -> None:
            nonlocal shown
            if part - shown >= 0.02 or part >= 1:
                shown = part
                self.async_update_progress(part)

        place = self._input[CONF_LOCATION]
        return await measure(
            fetch,
            place[CONF_LATITUDE],
            place[CONF_LONGITUDE],
            self._input[CONF_ELEVATION],
            self._input[CONF_SURFACE],
            progress,
        )

    async def async_step_retry(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Show the form again with what went wrong."""
        if self.source == SOURCE_RECONFIGURE:
            return await self.async_step_reconfigure()
        return await self.async_step_user()

    async def async_step_finish(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Store the place and its horizon."""
        assert self._task is not None
        ground, horizon = self._task.result()
        place = self._input[CONF_LOCATION]
        data = {
            CONF_LATITUDE: place[CONF_LATITUDE],
            CONF_LONGITUDE: place[CONF_LONGITUDE],
            CONF_ELEVATION: self._input[CONF_ELEVATION],
            CONF_SURFACE: self._input[CONF_SURFACE],
            CONF_GROUND: ground,
            CONF_HORIZON: horizon,
        }
        if self.source == SOURCE_RECONFIGURE:
            return self.async_update_reload_and_abort(
                self._get_reconfigure_entry(), title=self._input[CONF_NAME], data=data
            )
        return self.async_create_entry(title=self._input[CONF_NAME], data=data)
