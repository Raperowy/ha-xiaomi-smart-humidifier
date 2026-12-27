"""Constants for Rapway Xiaomi Humidifier."""

DOMAIN = "rapway_xiaomi_humidifier"
NAME = "Rapway Xiaomi Humidifier"

CONF_HOST = "host"
CONF_TOKEN = "token"

MODEL = "deerma.humidifier.jsq2w"  # Legacy config-entry unique-ID prefix; do not change.
SUPPORTED_MODELS = {MODEL, "xiaomi.humidifier.jsq2w"}
DEFAULT_NAME = "Xiaomi Smart Humidifier 2"

PLATFORMS = ["humidifier", "sensor", "binary_sensor", "switch"]

CONF_UPDATE_INTERVAL = "update_interval"
UPDATE_INTERVAL_SECONDS = 60
MAX_BACKOFF_SECONDS = 900
