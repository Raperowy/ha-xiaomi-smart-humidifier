"""Offline behavior tests with a simulated MIoT transport; no real IPs or tokens."""
import importlib
import sys
import time
import types
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = "custom_components.rapway_xiaomi_humidifier"
# Import the device module without requiring HA's runtime or real sockets.
package = types.ModuleType(PACKAGE)
package.__path__ = [str(ROOT / "custom_components" / "rapway_xiaomi_humidifier")]
sys.modules[PACKAGE] = package
miio = types.ModuleType("miio")
class DeviceException(Exception):
    pass
miio.DeviceException = DeviceException
miio.Device = object
sys.modules["miio"] = miio
d = importlib.import_module(PACKAGE + ".device")

VALUES = {"power": True, "fault": 0, "mode": 4, "target_humidity": 55,
          "relative_humidity": 52, "temperature": 22.5, "buzzer": False,
          "led_light": True, "tank_filed": False,
          "water_shortage_fault": False, "overwet_protect": True}


class FakeMiio:
    def __init__(self, model):
        self.model = model
        self.calls = []
        self.missing = set()
        self.fail_write = False
        self.active = 0
        self.max_active = 0

    def send(self, method, params, retry_count):
        self.active += 1
        self.max_active = max(self.max_active, self.active)
        try:
            self.calls.append((method, params, retry_count))
            time.sleep(.005)
            if method == "miIO.info":
                return {"model": self.model, "fw_ver": "test"}
            if method == "get_properties":
                return [dict(p, code=0, value=VALUES[p["did"]])
                        for p in params if p["did"] not in self.missing]
            if method == "set_properties":
                return [dict(p, code=-1 if self.fail_write else 0) for p in params]
            raise ValueError(method)
        finally:
            self.active -= 1


class DeviceTests(unittest.TestCase):
    def make_device(self, model="deerma.humidifier.jsq2w"):
        fake = FakeMiio(model)
        with patch.object(d, "Device", return_value=fake):
            device = d.XiaomiHumidifierDevice("127.0.0.1", "0" * 32)
        return device, fake

    def setUp(self):
        self.gap = patch.object(d, "MIN_REQUEST_GAP", 0)
        self.gap.start()
        self.addCleanup(self.gap.stop)

    def test_both_model_profiles_single_batch_and_cached_detection(self):
        for model in ("deerma.humidifier.jsq2w", "xiaomi.humidifier.jsq2w"):
            with self.subTest(model=model):
                client, fake = self.make_device(model)
                self.assertEqual(client.status().relative_humidity, 52)
                self.assertEqual(client.status().mode, d.OperationMode.Auto)
                self.assertEqual(client.model, model)
                self.assertEqual([x[0] for x in fake.calls],
                                 ["miIO.info", "get_properties", "get_properties"])
                self.assertEqual(len(fake.calls[1][1]), 11)
                self.assertTrue(all(x[2] == 1 for x in fake.calls))

    def test_custom_property_ids_and_absolute_writes(self):
        client, fake = self.make_device()
        client.status()
        self.assertEqual(d.PROPERTIES["tank_filed"], (7, 1))
        self.assertEqual(d.PROPERTIES["water_shortage_fault"], (7, 2))
        client.set_overwet_protect(False)
        self.assertEqual(fake.calls[-1][1], [
            {"did":"overwet_protect", "siid":7, "piid":6, "value":False}])
        client.off()
        self.assertEqual(fake.calls[-1][1][0]["value"], False)

    def test_optional_missing_is_unknown_and_power_missing_fails(self):
        client, fake = self.make_device()
        fake.missing.update(("led_light", "mode", "temperature", "tank_filed", "fault"))
        status = client.status()
        self.assertIsNone(status.led_light)
        self.assertIsNone(status.mode)
        self.assertIsNone(status.temperature)
        self.assertIsNone(status.tank_filed)
        fake.missing.add("power")
        with self.assertRaises(DeviceException):
            client.status()

    def test_standard_fault_fallback(self):
        client, fake = self.make_device()
        fake.missing.update(("tank_filed", "water_shortage_fault"))
        with patch.dict(VALUES, {"fault": 2}):
            status = client.status()
        self.assertTrue(status.tank_filed)
        self.assertFalse(status.water_shortage_fault)

    def test_write_rejection(self):
        client, fake = self.make_device()
        fake.fail_write = True
        with self.assertRaises(DeviceException):
            client.set_buzzer(False)

    def test_unknown_model_never_queries_or_writes(self):
        client, fake = self.make_device("unknown")
        with self.assertRaises(d.UnsupportedModel):
            client.status()
        self.assertEqual([x[0] for x in fake.calls], ["miIO.info"])

    def test_concurrent_commands_and_polls_never_overlap(self):
        client, fake = self.make_device()
        with ThreadPoolExecutor(max_workers=8) as pool:
            futures = [pool.submit(client.status if i % 2 else client.off) for i in range(12)]
            for future in futures:
                future.result()
        self.assertEqual(fake.max_active, 1)
        self.assertEqual(sum(call[0] == "miIO.info" for call in fake.calls), 1)

    def test_xiaomi_humidity_range(self):
        client, fake = self.make_device("xiaomi.humidifier.jsq2w")
        client.status()
        self.assertEqual(client.max_humidity, 70)
        with self.assertRaises(DeviceException):
            client.set_target_humidity(75)
        client.set_target_humidity(70)


if __name__ == "__main__":
    unittest.main()
