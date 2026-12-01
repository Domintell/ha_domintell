"""Creates Domintell light entities."""

from __future__ import annotations
import math


from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers import entity_registry as er
from homeassistant.components.light import (
    ATTR_RGBW_COLOR,
    ATTR_RGB_COLOR,
    ATTR_BRIGHTNESS,
    ColorMode,
    LightEntity,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.config_entries import ConfigEntry
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.util.color import (
    value_to_brightness,
    brightness_to_value,
)

from .domintell_api import DomintellGateway
from .domintell_api.controllers import LightsController
from .domintell_api.controllers.events import EventType
from .domintell_api.const import LED_INDICATOR_IO_TYPE_LIST
from .domintell_api.iotypes import DmxType
from .bridge import DomintellBridge
from .entity import DomintellEntity, module_found
from .const import DOMAIN


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up light from Config Entry."""
    bridge: DomintellBridge = config_entry.runtime_data
    api: DomintellGateway = bridge.api
    controller = api.lights

    @callback
    def async_add_entity(event_type: EventType, resource) -> None:
        """Add entity from Domintell resource."""
        # pylint: disable=unused-argument
        if not module_found(bridge.api, resource):
            return


        async_add_entities([DomintellLight(bridge, controller, resource)])

    # Add all current items in controller
    for item in controller:
        async_add_entity(EventType.RESOURCE_ADDED, item)

    # Register listener for new items only
    config_entry.async_on_unload(
        controller.subscribe(async_add_entity, event_filter=EventType.RESOURCE_ADDED)
    )


class DomintellLight(DomintellEntity, LightEntity):
    """Representation of a Domintell Light."""

    def __init__(self, bridge: DomintellBridge, controller: LightsController, resource):
        """Initialize a Domintell light."""
        self._bridge = bridge
        self._api = bridge.api
        self._controller = controller
        self._resource = resource
        self._logger = bridge.logger

        self._brightness: int = 0
        self._color_rgbw: tuple = (0, 0, 0, 0)
        self._color_rgb: tuple = (0, 0, 0)

        self._name = self._resource.io_name
        self._state = self._resource.state
        self._color_mode = self._resource.color_mode
        if hasattr(self._resource, "brightness_scale"):
            self._brightness_scale = self._resource.brightness_scale
            self._brightness = self._resource.brightness

        self._attr_has_entity_name = True
        self._attr_should_poll = False
        self._attr_assumed_state = False

        # By default indicator light must be desabled and not visible
        if self._resource.io_type in LED_INDICATOR_IO_TYPE_LIST:
            self._attr_entity_registry_enabled_default = False
            self._attr_entity_registry_visible_default = False

        module = self._api.modules.get_module_of_io(self._resource.id)
        device_id = f"{self._bridge.config_entry.unique_id}_{module.id}"
        self._attr_unique_id = f"{device_id}_{resource.id}"

        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, device_id)},
        )

        # Case of Lights group
        self._status_ref_io: str | None = None
        if self._resource.module_type == "MEM":
            self._color_mode = set()
            ref_io: str = self._resource.ref_io

            if ref_io is not None:
                self._status_ref_io = self._api.modules.get_io(ref_io)
                if self._status_ref_io is not None:
                    self._color_mode = self._status_ref_io.color_mode
                    self._state = self._status_ref_io.state
                    if hasattr(self._resource, "brightness_scale"):
                        self._brightness_scale = self._status_ref_io.brightness_scale
                        self._brightness = self._status_ref_io.brightness

        self._attr_supported_color_modes: set[ColorMode] = set()

        if ColorMode.RGBW in self._color_mode:
            self._attr_supported_color_modes.add(ColorMode.RGBW)

        elif ColorMode.RGB in self._color_mode:
            self._attr_supported_color_modes.add(ColorMode.RGB)

        elif ColorMode.BRIGHTNESS in self._color_mode:
            self._attr_supported_color_modes.add(ColorMode.BRIGHTNESS)

        if not self._attr_supported_color_modes:
            self._attr_supported_color_modes.add(ColorMode.ONOFF)

        if getattr(self._resource, "dmx_type", None) == DmxType.UNKNOWN:
            self._logger.warning(
                f"DMX slave {self._resource.id} ({self._name}) is not configured "
                "(DMX type 0): on / off only. Please check its configuration "
                "in GoldenGate."
            )

        if self._resource.module_type != "MEM":
            if hasattr(self._resource, "light_type"):
                self._attr_extra_state_attributes = {
                    "light_type": self._resource.light_type
                }

    @property
    def name(self) -> str:
        """Return the display name of this light."""
        return self._name

    @property
    def is_on(self) -> bool | None:
        """Return true if light is on."""
        if self._status_ref_io is not None:
            return self._status_ref_io.is_on()
        return self._resource.is_on()

    @property
    def _color_io(self):
        """IO holding the color: the reference IO for a group."""
        if self._status_ref_io is not None:
            return self._status_ref_io
        return self._resource

    @property
    def rgb_color(self) -> tuple | None:
        """Return the RGB color value of this light (at full value)."""
        if self.color_mode == ColorMode.RGB:
            return self._color_io.display_color()[:3]
        else:
            return None

    @property
    def rgbw_color(self) -> tuple | None:
        """Return the RGBW color value of this light (at full value)."""
        if self.color_mode == ColorMode.RGBW:
            return self._color_io.display_color()[:4]
        else:
            return None

    @property
    def brightness(self) -> int | None:
        """Return the brightness of this light between 0..100."""
        return value_to_brightness(self._brightness_scale, self._brightness)

    @property
    def color_mode(self) -> ColorMode | None:
        """Return the color mode of the light."""

        if ColorMode.RGBW in self._color_mode:
            color_mode = ColorMode.RGBW
        elif ColorMode.RGB in self._color_mode:
            color_mode = ColorMode.RGB
        elif ColorMode.BRIGHTNESS in self._color_mode:
            color_mode = ColorMode.BRIGHTNESS
        else:
            color_mode = ColorMode.ONOFF

        return color_mode

    async def async_turn_on(self, **kwargs) -> None:
        """Turn the light on.

        A color and a brightness given together are sent together: the color
        at full value and the brightness on its own (see the light model in
        iotypes.light_targets).
        """

        level: int | None = None
        if ATTR_BRIGHTNESS in kwargs:
            level = math.ceil(
                brightness_to_value(self._brightness_scale, kwargs[ATTR_BRIGHTNESS])
            )

        color: dict | None = None
        if ATTR_RGBW_COLOR in kwargs:
            self._color_rgbw = kwargs[ATTR_RGBW_COLOR]
            color = dict(zip(("r", "g", "b", "w"), self._color_rgbw))
        elif ATTR_RGB_COLOR in kwargs:
            self._color_rgb = kwargs[ATTR_RGB_COLOR]
            color = dict(zip(("r", "g", "b"), self._color_rgb))

        if color is not None:
            await self._resource.set_color(color, level)
        elif level is not None:
            await self._resource.set_value(level)
        else:
            await self._resource.turn_on()

    async def async_turn_off(self, **kwargs) -> None:
        """Turn the light off."""
        # pylint: disable=unused-argument

        await self._resource.turn_off()

    @callback
    def _handle_event(self, event_type: EventType, resource) -> None:
        """Handle status event for this resource."""
        # pylint: disable=unused-argument

        if event_type == EventType.RESOURCE_DELETED:
            entity_reg = er.async_get(self.hass)
            entity_reg.async_remove(self.entity_id)
            return

        if event_type == EventType.RESOURCE_UPDATED:
            self._state = (
                self._status_ref_io.state
                if self._status_ref_io is not None
                else self._resource.state
            )

            if self._status_ref_io is not None or hasattr(self._resource, "brightness"):
                self._brightness = (
                    self._status_ref_io.brightness
                    if self._status_ref_io is not None
                    else self._resource.brightness
                )
            self.async_write_ha_state()

    async def async_added_to_hass(self) -> None:
        """Call when entity is added."""
        await super().async_added_to_hass()

        # Add value_changed callbacks.
        self.async_on_remove(
            self._controller.subscribe(
                self._handle_event,
                self._resource.id,
                (EventType.RESOURCE_UPDATED, EventType.RESOURCE_DELETED),
            )
        )

        if self._status_ref_io is not None:
            self.async_on_remove(
                self._controller.subscribe(
                    self._handle_event,
                    self._status_ref_io.id,
                    (EventType.RESOURCE_UPDATED, EventType.RESOURCE_DELETED),
                )
            )
