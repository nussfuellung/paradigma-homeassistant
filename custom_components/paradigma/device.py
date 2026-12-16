"""Shared device information for the Paradigma controller."""

from homeassistant.config_entries import ConfigEntry
from homeassistant.helpers.device_registry import DeviceInfo

from .const import DEFAULT_NAME, DOMAIN, controller_model


def controller_device_info(entry: ConfigEntry) -> DeviceInfo:
    """Keep the same device identity when the selected controller changes."""
    return DeviceInfo(
        identifiers={(DOMAIN, entry.entry_id)},
        name=DEFAULT_NAME,
        manufacturer="Paradigma",
        model=controller_model(entry.data) or "Paradigma Heizungsregler",
    )
