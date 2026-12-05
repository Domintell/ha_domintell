"""Provides device actions for Domintell: execute the links of an input."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.const import CONF_DEVICE_ID, CONF_DOMAIN, CONF_TYPE
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import Context, HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.typing import ConfigType, TemplateVarsType

from .const import (
    DOMAIN,
    BUTTON_DEVICE_ACTIONS_LONG_TYPES,
    BUTTON_DEVICE_ACTIONS_SHORT_TYPES,
    CONF_DURATION,
    CONF_SUBTYPE,
    GESTURE_DEVICE_ACTIONS_TYPES,
    MOTION_DEVICE_ACTIONS_TYPES,
)
from .device_trigger import get_device_config_entry_ids, get_domintell_device_id
from .domintell_api.iotypes import (
    LINK_NONE,
    LINK_SHORT_AND_LONG_PUSH,
    LONG_PUSH_MIN_DURATION,
    GestureState,
    MotionState,
)

ACTION_SCHEMA = cv.DEVICE_ACTION_BASE_SCHEMA.extend(
    {
        vol.Required(CONF_TYPE): str,
        vol.Required(CONF_SUBTYPE): str,
        vol.Optional(CONF_DURATION): vol.All(
            vol.Coerce(float), vol.Range(min=LONG_PUSH_MIN_DURATION)
        ),
    }
)

GESTURE_STATES = {
    "gesture_right": GestureState.GESTURE_RIGHT,
    "gesture_left": GestureState.GESTURE_LEFT,
    "gesture_up": GestureState.GESTURE_UP,
    "gesture_down": GestureState.GESTURE_DOWN,
    "gesture_push": GestureState.GESTURE_PUSH,
}

MOTION_STATES = {
    "start_detection": MotionState.START_DETECTION,
    "end_detection": MotionState.END_DETECTION,
}


def _get_api(hass: HomeAssistant, device_entry: dr.DeviceEntry):
    """Return the Domintell api of a loaded config entry of this device."""
    for conf_entry_id in get_device_config_entry_ids(device_entry):
        config_entry = hass.config_entries.async_get_entry(conf_entry_id)
        if (
            config_entry is not None
            and config_entry.domain == DOMAIN
            and config_entry.state is ConfigEntryState.LOADED
        ):
            return config_entry.runtime_data.api
    return None


def _get_module(hass: HomeAssistant, device_id: str):
    """Return the api and the Domintell module of a device."""
    device_entry = dr.async_get(hass).async_get(device_id)
    if device_entry is None:
        return None, None

    api = _get_api(hass, device_entry)
    identifier = get_domintell_device_id(device_entry)
    if api is None or not identifier or "_" not in identifier:
        return api, None

    return api, api.modules.get_module(identifier.split("_")[1])


def io_link_actions(resource) -> tuple[list[str], str] | None:
    """Return (action types, subtype) of the links of an IO, None if it has none."""
    match resource.io_type:
        case 2:  # TypeInputIo
            if resource.link_type == LINK_NONE:
                return None
            if resource.link_type == LINK_SHORT_AND_LONG_PUSH:
                return BUTTON_DEVICE_ACTIONS_LONG_TYPES, f"button {resource.io_offset}"
            return BUTTON_DEVICE_ACTIONS_SHORT_TYPES, f"button {resource.io_offset}"

        case 53:  # TypeInputTriggerIo
            if resource.link_type == LINK_NONE:
                return None
            return BUTTON_DEVICE_ACTIONS_SHORT_TYPES, f"input {resource.io_offset}"

        case 34:  # TypeMovIo
            if resource.link_type == LINK_NONE:
                return None
            return MOTION_DEVICE_ACTIONS_TYPES, f"detector {resource.io_offset}"

        case 49:  # TypeGestureIo: empty extra info = link (no information yet)
            if not resource.has_link:
                return None
            return GESTURE_DEVICE_ACTIONS_TYPES, f"gesture {resource.io_offset}"

    return None


def _ios_actions(module) -> list[tuple[Any, str, str]]:
    """Return (io, action type, subtype) for each link of the module."""
    actions = []
    for resource in module:
        links = io_link_actions(resource)
        if links is None:
            continue
        types, subtype = links
        actions.extend((resource, action_type, subtype) for action_type in types)

    return actions


async def async_execute_link(io, action_type: str, duration: float | None) -> None:
    """Execute one link of an IO (device action and execute_link service)."""
    match action_type:
        case "short_press":
            await io.short_push()
        case "long_press":
            await io.long_push(duration or LONG_PUSH_MIN_DURATION)
        case "start_detection" | "end_detection":
            await io.execute_link(MOTION_STATES[action_type])
        case _:
            await io.execute_link(GESTURE_STATES[action_type])


async def async_get_actions(
    hass: HomeAssistant, device_id: str
) -> list[dict[str, Any]]:
    """List device actions for Domintell devices."""
    _api, module = _get_module(hass, device_id)
    if module is None:
        return []

    return [
        {
            CONF_DEVICE_ID: device_id,
            CONF_DOMAIN: DOMAIN,
            CONF_TYPE: action_type,
            CONF_SUBTYPE: subtype,
        }
        for _io, action_type, subtype in _ios_actions(module)
    ]


async def async_get_action_capabilities(
    hass: HomeAssistant, config: ConfigType
) -> dict[str, vol.Schema]:
    """List action capabilities: the duration of a long press."""
    if config[CONF_TYPE] != "long_press":
        return {}

    return {
        "extra_fields": vol.Schema(
            {
                vol.Optional(CONF_DURATION, default=LONG_PUSH_MIN_DURATION): vol.All(
                    vol.Coerce(float), vol.Range(min=LONG_PUSH_MIN_DURATION)
                ),
            }
        )
    }


async def async_call_action_from_config(
    hass: HomeAssistant,
    config: ConfigType,
    variables: TemplateVarsType,
    context: Context | None,
) -> None:
    """Execute the links of an input."""
    api, module = _get_module(hass, config[CONF_DEVICE_ID])
    if api is None or module is None:
        raise HomeAssistantError(
            translation_domain=DOMAIN, translation_key="action_device_not_found"
        )

    if not api.is_connected:
        raise HomeAssistantError(
            translation_domain=DOMAIN, translation_key="gateway_not_connected"
        )

    action_type = config[CONF_TYPE]
    subtype = config[CONF_SUBTYPE]
    io = next(
        (
            resource
            for resource, a_type, a_subtype in _ios_actions(module)
            if a_type == action_type and a_subtype == subtype
        ),
        None,
    )
    if io is None:
        raise HomeAssistantError(
            translation_domain=DOMAIN,
            translation_key="action_link_not_found",
            translation_placeholders={"action": action_type, "subtype": subtype},
        )

    await async_execute_link(io, action_type, config.get(CONF_DURATION))
