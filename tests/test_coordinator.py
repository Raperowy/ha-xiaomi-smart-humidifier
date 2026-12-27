"""Offline coordinator and entity identity regression tests (HA API doubles)."""
import importlib
import sys
import types
import unittest
from datetime import timedelta
from unittest.mock import AsyncMock, MagicMock, patch

# Reuse the isolated package and miio double created by test_device.
import test_device as td

def module(name, **attributes):
    result = types.ModuleType(name)
    result.__dict__.update(attributes)
    sys.modules[name] = result
    return result

class FakeCoordinator:
    def __init__(self, hass, logger, **kwargs):
        self.hass = hass
        self.update_interval = kwargs["update_interval"]
        self.async_request_refresh = AsyncMock()

class FakeCoordinatorEntity:
    def __init__(self, coordinator):
        self.coordinator = coordinator

class UpdateFailed(Exception):
    pass

class HomeAssistantError(Exception):
    pass

module("homeassistant")
module("homeassistant.config_entries", ConfigEntry=object)
module("homeassistant.core", HomeAssistant=object)
module("homeassistant.exceptions", HomeAssistantError=HomeAssistantError)
module("homeassistant.helpers")
module("homeassistant.helpers.debounce", Debouncer=MagicMock)
module("homeassistant.helpers.update_coordinator", DataUpdateCoordinator=FakeCoordinator,
       UpdateFailed=UpdateFailed, CoordinatorEntity=FakeCoordinatorEntity)
module("homeassistant.helpers.device_registry", DeviceInfo=lambda **kwargs: kwargs)

c = importlib.import_module(td.PACKAGE + ".coordinator")
e = importlib.import_module(td.PACKAGE + ".entity")

class CoordinatorTests(unittest.IsolatedAsyncioTestCase):
    def make_coordinator(self, options=None):
        entry = types.SimpleNamespace(entry_id="old-entry-id",
                data={"host":"127.0.0.1", "token":"0"*32}, options=options or {})
        hass = types.SimpleNamespace(async_add_executor_job=AsyncMock(side_effect=lambda fn: fn()))
        fake = MagicMock(model="xiaomi.humidifier.jsq2w", firmware="1.0.5")
        with patch.object(c, "XiaomiHumidifierDevice", return_value=fake):
            coordinator = c.XiaomiHumidifierCoordinator(hass, entry)
        return coordinator, fake, entry

    async def test_backoff_cap_and_recovery(self):
        coordinator, fake, _ = self.make_coordinator()
        fake.status.side_effect = td.DeviceException("offline")
        for interval in (120, 240, 480, 900, 900):
            with self.assertRaises(UpdateFailed):
                await coordinator._async_update_data()
            self.assertEqual(coordinator.update_interval, timedelta(seconds=interval))
        fake.status.side_effect = None
        await coordinator._async_update_data()
        self.assertEqual(coordinator.update_interval, timedelta(seconds=60))

    async def test_command_ack_refresh_and_failed_command_no_refresh(self):
        coordinator, fake, _ = self.make_coordinator()
        await coordinator.async_command(fake.off)
        coordinator.async_request_refresh.assert_awaited_once()
        fake.off.side_effect = td.DeviceException("failed")
        with self.assertRaises(HomeAssistantError):
            await coordinator.async_command(fake.off)
        coordinator.async_request_refresh.assert_awaited_once()

    async def test_polling_options_and_unchanged_identity(self):
        coordinator, _, entry = self.make_coordinator({"update_interval": 120})
        self.assertEqual(coordinator.update_interval, timedelta(seconds=120))
        for key in ("humidifier", "humidity", "temperature", "no_water", "tank_detached",
                    "led", "buzzer", "overwet_protection"):
            entity = e.XiaomiHumidifierEntity(coordinator, key)
            self.assertEqual(entity._attr_unique_id, f"{entry.entry_id}_{key}")
            self.assertEqual(entity._attr_device_info["identifiers"],
                             {("rapway_xiaomi_humidifier", entry.entry_id)})
        self.assertEqual(entry.data, {"host":"127.0.0.1", "token":"0"*32})
