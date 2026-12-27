"""Small, model-aware local MIoT client for the two JSQ2W variants."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from threading import Lock
from time import monotonic, sleep

from miio import Device, DeviceException

from .const import SUPPORTED_MODELS

# Both JSQ2W specifications expose these same service/property IDs.
# In particular, 7/3 is a read-only sensor fault, NOT overwet protection.
PROPERTIES = {
    "power": (2, 1),
    "fault": (2, 2),
    "mode": (2, 5),
    "target_humidity": (2, 6),
    "relative_humidity": (3, 1),
    "temperature": (3, 7),
    "buzzer": (5, 1),
    "led_light": (6, 1),
    "tank_filed": (7, 1),
    "water_shortage_fault": (7, 2),
    "overwet_protect": (7, 6),
}

WRITABLE = {"power", "mode", "target_humidity", "buzzer", "led_light", "overwet_protect"}
MIN_REQUEST_GAP = 0.5


class UnsupportedModel(DeviceException):
    """The device is not one of the known JSQ2W variants."""


class OperationMode(Enum):
    Low = 1
    Mid = 2
    High = 3
    Auto = 4


@dataclass(frozen=True)
class HumidifierStatus:
    is_on: bool
    relative_humidity: int | None
    target_humidity: int | None
    mode: OperationMode | None
    temperature: float | None
    buzzer: bool | None
    led_light: bool | None
    tank_filed: bool | None
    water_shortage_fault: bool | None
    overwet_protect: bool | None


def _bool(value):
    return value if isinstance(value, bool) else None


def _number(value):
    return value if type(value) in (int, float) else None


def _humidity(value):
    value = _number(value)
    return int(value) if value is not None and 0 <= value <= 100 else None


class XiaomiHumidifierDevice:
    """Serialize all requests, including when an executor job is cancelled."""

    def __init__(self, host: str, token: str) -> None:
        self._device = Device(host, token, timeout=5)
        self._lock = Lock()
        self._last_request_end = None
        self.model = None
        self.firmware = None

    def _send(self, method, params=None):
        if self._last_request_end is not None:
            delay = MIN_REQUEST_GAP - (monotonic() - self._last_request_end)
            if delay > 0:
                sleep(delay)
        try:
            # One retry, rather than python-miio's three. Writes are absolute.
            return self._device.send(method, params, retry_count=1)
        finally:
            self._last_request_end = monotonic()

    def _detect(self):
        if self.model is not None:
            return
        info = self._send("miIO.info")
        if not isinstance(info, dict) or info.get("model") not in SUPPORTED_MODELS:
            model = info.get("model") if isinstance(info, dict) else None
            if not isinstance(model, str):
                raise DeviceException("Device did not report a model")
            raise UnsupportedModel(f"Unsupported humidifier model: {model}")
        self.model = info["model"]
        self.firmware = info.get("fw_ver")

    def status(self) -> HumidifierStatus:
        """Read all properties in one packet. No per-entity polling."""
        with self._lock:
            self._detect()
            result = self._send("get_properties", [
                {"did": key, "siid": siid, "piid": piid}
                for key, (siid, piid) in PROPERTIES.items()
            ])
        if not isinstance(result, list):
            raise DeviceException("Invalid property response")
        by_pair = {pair: name for name, pair in PROPERTIES.items()}
        values = {}
        for prop in result:
            if not isinstance(prop, dict) or prop.get("code") != 0:
                continue
            # Most firmware echoes SIID/PIID; some replies only echo our DID.
            pair = (prop.get("siid"), prop.get("piid"))
            key = by_pair.get(pair)
            if pair == (None, None) and prop.get("did") in PROPERTIES:
                key = prop["did"]
            if key is not None:
                values[key] = prop.get("value")
        power = _bool(values.get("power"))
        if power is None:
            raise DeviceException("Missing valid power state")
        try:
            mode = OperationMode(values.get("mode"))
        except (ValueError, TypeError):
            mode = None
        fault = values.get("fault")
        tank = _bool(values.get("tank_filed"))
        water = _bool(values.get("water_shortage_fault"))
        # Standard fault property is a safe fallback only for known fault codes.
        if type(fault) is int and fault in (0, 1, 2):
            if tank is None:
                tank = fault == 2
            if water is None:
                water = fault == 1
        return HumidifierStatus(
            is_on=power,
            relative_humidity=_humidity(values.get("relative_humidity")),
            target_humidity=_humidity(values.get("target_humidity")),
            mode=mode,
            temperature=_number(values.get("temperature")),
            buzzer=_bool(values.get("buzzer")),
            led_light=_bool(values.get("led_light")),
            tank_filed=tank,
            water_shortage_fault=water,
            overwet_protect=_bool(values.get("overwet_protect")),
        )

    @property
    def max_humidity(self):
        # Preserve the legacy Deerma UI range; Xiaomi's published range is 40–70.
        return 70 if self.model == "xiaomi.humidifier.jsq2w" else 80

    def _set(self, key, value):
        if key not in WRITABLE:
            raise ValueError(f"Property {key} is not writable")
        with self._lock:
            self._detect()
            if key == "target_humidity" and not 40 <= value <= self.max_humidity:
                raise DeviceException(f"Target humidity must be 40–{self.max_humidity}%")
            siid, piid = PROPERTIES[key]
            result = self._send("set_properties", [
                {"did": key, "siid": siid, "piid": piid, "value": value}
            ])
            if not isinstance(result, list) or not any(
                isinstance(prop, dict)
                and (
                    (prop.get("siid"), prop.get("piid")) == (siid, piid)
                    or (prop.get("siid") is None and prop.get("piid") is None
                        and prop.get("did") == key)
                )
                and prop.get("code") == 0
                for prop in result
            ):
                raise DeviceException(f"Device did not acknowledge {key}")
            return result

    def on(self):
        return self._set("power", True)

    def off(self):
        return self._set("power", False)

    def set_mode(self, mode: OperationMode):
        return self._set("mode", mode.value)

    def set_target_humidity(self, humidity: int):
        return self._set("target_humidity", humidity)

    def set_light(self, enabled: bool):
        return self._set("led_light", enabled)

    def set_buzzer(self, enabled: bool):
        return self._set("buzzer", enabled)

    def set_overwet_protect(self, enabled: bool):
        return self._set("overwet_protect", enabled)
