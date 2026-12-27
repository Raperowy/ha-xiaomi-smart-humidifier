"""Shared polling, serialized commands and recovery for each humidifier."""

from __future__ import annotations

from datetime import timedelta
from functools import partial
import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.debounce import Debouncer
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from miio import DeviceException

from .const import (
    CONF_HOST, CONF_TOKEN, CONF_UPDATE_INTERVAL, DOMAIN,
    UPDATE_INTERVAL_SECONDS, MAX_BACKOFF_SECONDS,
)
from .device import XiaomiHumidifierDevice

_LOGGER = logging.getLogger(__name__)


class XiaomiHumidifierCoordinator(DataUpdateCoordinator):
    """Coordinate one batch per device, with no overlapping network calls."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.entry = entry
        self.device = XiaomiHumidifierDevice(entry.data[CONF_HOST], entry.data[CONF_TOKEN])
        self.base_interval = entry.options.get(CONF_UPDATE_INTERVAL, UPDATE_INTERVAL_SECONDS)
        self._failures = 0

        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN}_{entry.entry_id}",
            update_interval=timedelta(seconds=self.base_interval),
            # Coalesce commands such as LED + buzzer changes.
            request_refresh_debouncer=Debouncer(
                hass, _LOGGER, cooldown=3, immediate=False
            ),
        )

    async def _async_update_data(self):
        try:
            status = await self.hass.async_add_executor_job(self.device.status)
        except (DeviceException, OSError) as err:
            self._failures += 1
            delay = min(MAX_BACKOFF_SECONDS, self.base_interval * 2 ** min(self._failures, 10))
            self.update_interval = timedelta(seconds=delay)
            raise UpdateFailed(f"Cannot communicate with humidifier: {err}") from err

        self._failures = 0
        self.update_interval = timedelta(seconds=self.base_interval)
        return status

    async def async_command(self, method, *args):
        """Run an absolute command; refresh only after a positive acknowledgement."""
        try:
            result = await self.hass.async_add_executor_job(partial(method, *args))
        except (DeviceException, OSError) as err:
            raise HomeAssistantError(f"Humidifier command failed: {err}") from err

        await self.async_request_refresh()
        return result
