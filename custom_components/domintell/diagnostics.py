"""Diagnostics support for Domintell."""

from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_USERNAME
from homeassistant.core import HomeAssistant

from .bridge import DomintellBridge

# Network address and credentials are hidden. The identifiers of the modules
# and IOs are kept: without them nothing can be diagnosed.
TO_REDACT = {CONF_HOST, CONF_USERNAME, CONF_PASSWORD, "ip"}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: ConfigEntry
) -> dict[str, Any]:
    """Return diagnostics for a config entry."""

    bridge: DomintellBridge = entry.runtime_data
    data = await bridge.api.get_diagnostics()
    data["entry"] = dict(entry.data)
    return async_redact_data(data, TO_REDACT)


# async def async_get_device_diagnostics(
#     hass: HomeAssistant, entry: ConfigEntry, device: DeviceEntry
# ) -> dict[str, Any]:
#     """Return diagnostics for a device."""

#     bridge: DomintellBridge = entry.runtime_data
#     return await bridge.api.get_diagnostics()
