"""Constants for the Paradigma integration."""
from homeassistant.const import Platform

DOMAIN = "paradigma"
DEFAULT_NAME = "Paradigma Heizung"
DEFAULT_PORT = 502
CONF_SLAVE_ID = "slave_id"
DEFAULT_SLAVE_ID = 1
DEFAULT_SCAN_INTERVAL = 30

CONF_SOLAR = "solar_installed"
CONF_HK2 = "hk2_installed"
CONF_POOL = "pool_installed"
CONF_ROOM = "room_sensor_installed"
CONF_BOILER = "boiler_installed"
CONF_WOOD = "wood_installed"
CONF_EMS = "ems_installed"
CONF_CONTROLLER = "controller"

CONTROLLER_PROFILES = {
    "SystaComfort II": "th_3000",
    "Compact C": "th_3000",
    "SystaSmartC": "th_2833",
    "SystaSmartC II": "th_2833",
}

DEFAULT_HK_STATUS_PROFILE = "th_3000"
HK_STATUS_TABLES = {
    # TH-3000, p. 21, plus control_system for compatibility with v2.6.4.
    "th_3000": {
        0: "off", 1: "outdoor_limit", 2: "room_limit", 3: "buffer_block",
        4: "dhw_priority", 6: "frost", 7: "solar_excess", 8: "preheat",
        9: "normal", 10: "comfort", 11: "reduced", 16: "station_dhw",
        17: "screed", 25: "control_system",
    },
    # TH-2833, p. 16. Keep the state keys used in v2.6.0.
    "th_2833": {
        0: "off", 1: "heating", 2: "push", 3: "hold", 4: "blocked",
        5: "startup", 6: "frost", 7: "screed", 8: "cooling_excess",
        9: "manual", 10: "emergency", 11: "not_installed", 12: "cooling_active",
    },
}

PLATFORMS = [Platform.SENSOR, Platform.NUMBER, Platform.SWITCH, Platform.WATER_HEATER, Platform.SELECT]


def controller_model(data) -> str | None:
    """Only report an explicitly selected controller model."""
    model = data.get(CONF_CONTROLLER)
    if isinstance(model, str) and model in CONTROLLER_PROFILES:
        return model
    return None


def hk_status_profile(data) -> str:
    """Resolve the heating circuit profile for this config entry."""
    return CONTROLLER_PROFILES.get(controller_model(data), DEFAULT_HK_STATUS_PROFILE)
