"""Config flow for Rapway Xiaomi Humidifier."""

from __future__ import annotations

import re

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.const import CONF_HOST
from homeassistant.core import callback

from miio import DeviceException
from .device import XiaomiHumidifierDevice, UnsupportedModel

from .const import (CONF_TOKEN, DEFAULT_NAME, DOMAIN, MODEL,
                    CONF_UPDATE_INTERVAL, UPDATE_INTERVAL_SECONDS)

TOKEN_RE = re.compile(r"^[0-9a-fA-F]{32}$")


class RapwayXiaomiHumidifierConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle config flow."""

    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return HumidifierOptionsFlow()

    async def async_step_user(self, user_input=None):
        errors = {}

        if user_input is not None:
            host = user_input[CONF_HOST].strip()
            token = user_input[CONF_TOKEN].strip()

            if not TOKEN_RE.fullmatch(token):
                errors[CONF_TOKEN] = "invalid_token"
            else:
                device = XiaomiHumidifierDevice(host, token)
                try:
                    status = await self.hass.async_add_executor_job(device.status)
                    if status is None:
                        raise DeviceException("Empty status")
                except UnsupportedModel:
                    errors["base"] = "unsupported_model"
                except (DeviceException, OSError, ValueError):
                    errors["base"] = "cannot_connect"
                else:
                    await self.async_set_unique_id(f"{MODEL}_{host}")
                    self._abort_if_unique_id_configured(
                        updates={CONF_HOST: host, CONF_TOKEN: token}
                    )

                    return self.async_create_entry(
                        title=DEFAULT_NAME,
                        data={
                            CONF_HOST: host,
                            CONF_TOKEN: token,
                        },
                    )

        schema = vol.Schema(
            {
                vol.Required(CONF_HOST): str,
                vol.Required(CONF_TOKEN): str,
            }
        )

        return self.async_show_form(
            step_id="user",
            data_schema=schema,
            errors=errors,
        )

class HumidifierOptionsFlow(config_entries.OptionsFlow):
    """Configure a safe per-device polling interval."""

    async def async_step_init(self, user_input=None):
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema({
                vol.Required(
                    CONF_UPDATE_INTERVAL,
                    default=self.config_entry.options.get(
                        CONF_UPDATE_INTERVAL, UPDATE_INTERVAL_SECONDS
                    ),
                ): vol.All(vol.Coerce(int), vol.Range(min=30, max=300)),
            }),
        )
