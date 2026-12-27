<p align="center">
  <img src="https://raw.githubusercontent.com/Raperowy/ha-xiaomi-smart-humidifier/main/assets/logo.png" width="150" alt="Xiaomi Smart Humidifier logo">
</p>

# Xiaomi Smart Humidifier for Home Assistant

A fully local Home Assistant integration for **Xiaomi Smart Humidifier 2 / Xiaomi Humidifier 2 / Xiaomi Smart Humidifier 2 EU**, supporting the Deerma and Xiaomi JSQ2W model identifiers.

**No Xiaomi Cloud is required for normal operation.**

<p align="center">
  <img src="https://raw.githubusercontent.com/Raperowy/ha-xiaomi-smart-humidifier/main/assets/banner.png" alt="Xiaomi Smart Humidifier 2 local Home Assistant integration">
</p>

## Supported devices

### Xiaomi Smart Humidifier 2

**Model support:**

| Product | Model / identifier | Status |
| --- | --- | --- |
| Xiaomi Smart Humidifier 2 | `deerma.humidifier.jsq2w` | ✅ Tested |
| Xiaomi Humidifier 2 | `deerma.humidifier.jsq2w` | ✅ Tested |
| Xiaomi Smart Humidifier 2 EU | `deerma.humidifier.jsq2w` | ✅ Tested |
| Deerma JSQ2W | `deerma.humidifier.jsq2w` | ✅ Tested |

| Xiaomi Smart Humidifier 2 | `xiaomi.humidifier.jsq2w` | Experimental in 0.4.0 (MIoT specification verified; hardware validation pending) |

Only these two model identifiers are supported.

## Why this integration?

The integration communicates directly with the humidifier over the local network using MiIO. Once configured, Home Assistant does not need Xiaomi Cloud credentials for normal control or status polling.

All entities are grouped under **one Home Assistant device** instead of exposing only a fan entity with additional attributes.

## Features

- Fan power control
- Preset modes: **Low / Mid / High / Auto**
- Target humidity: **40–80%** (legacy Deerma range), **40–70%** (Xiaomi)
- LED on/off
- Buzzer on/off
- Overwet protection on/off
- Current humidity
- Current temperature
- No-water status
- Water-tank-detached status
- Home Assistant Device Registry support
- Local polling
- Config flow setup from the Home Assistant UI

## Requirements

You need:

- Xiaomi Smart Humidifier 2 / Deerma JSQ2W
- The humidifier's local IP address
- Its 32-character MiIO token
- Home Assistant with network access to the humidifier

For best reliability, reserve the humidifier's IP address in your router or DHCP server.

## Installation with HACS

Until this repository is available in the default HACS store:

1. Open HACS.
2. Open **Custom repositories**.
3. Add this repository as an **Integration**.
4. Install **Xiaomi Smart Humidifier**.
5. Restart Home Assistant.
6. Go to **Settings → Devices & services → Add integration**.
7. Search for **Xiaomi Smart Humidifier**.
8. Enter the local IP address and 32-character MiIO token.

## Manual installation

Copy:

`custom_components/rapway_xiaomi_humidifier`

to:

`/config/custom_components/rapway_xiaomi_humidifier`

Restart Home Assistant and add **Xiaomi Smart Humidifier** from **Settings → Devices & services**.

## Local operation and privacy

Normal operation is local:

**Home Assistant ⇄ LAN ⇄ Xiaomi Smart Humidifier 2**

The integration does not require your Xiaomi account username or password and does not depend on Xiaomi Cloud for normal polling and control.

## Updating from the early test build

The internal integration domain remains `rapway_xiaomi_humidifier`, preserving compatibility with the original test build. Existing config entries therefore do not need to be recreated when updating the component files.

## Upgrading from 0.3.1 to 0.4.0

Replace the existing component files (or update via HACS if published) and restart Home Assistant. **Do not remove or re-add the integration.** Existing IPs, tokens, config entry IDs, device identifiers, entity unique IDs and entity IDs are retained. The model is detected from the device on startup; no manual migration is needed. A previously disabled config entry remains disabled until you enable it.

### 0.4.0 stability changes

- One batched local status read per device every 60 seconds by default (30–300 seconds via Configure).
- All requests to a device are serialized, with a minimum 500 ms gap; one protocol retry instead of three.
- Exponential polling backoff on communication failures, capped at 15 minutes; normal polling resumes on recovery.
- Positive MIoT acknowledgements required for writes; post-command refreshes are debounced.
- Correct JSQ2W tank and water-shortage properties (7/1 and 7/2) and writable overwet-protection switch (7/6, not sensor fault 7/3).
- Missing optional readings are unknown, rather than incorrectly reported as OFF.
- Actual model and firmware are displayed in device information.

## Known limitations

- The Xiaomi-branded JSQ2W variant is experimental until tested on actual hardware with 0.4.0. Firmware hangs may still require a physical restart.
- Obtaining the MiIO token is currently outside the scope of the integration.
- The humidifier must remain reachable from the Home Assistant host over the LAN.

## Credits

Built using the excellent [`python-miio`](https://github.com/rytilahti/python-miio) project and inspired by the Xiaomi device support work of the Home Assistant community.

## License

MIT
