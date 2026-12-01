"""Creates Domintell number entities."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers import entity_registry as er
from homeassistant.core import HomeAssistant, callback
from homeassistant.config_entries import ConfigEntry
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.components.number import (
    NumberEntity,
    NumberMode,
)
from homeassistant.const import EntityCategory, UnitOfFrequency


from .domintell_api import DomintellGateway
from .domintell_api.controllers import MediaPlayersController, VariablesController
from .domintell_api.iotypes import SOUND_FREQUENCY_RANGE, SOUND_FREQUENCY_STEP
from .domintell_api.controllers.events import EventType
from .bridge import DomintellBridge
from .entity import DomintellEntity, module_found
from .const import DOMAIN


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up number from Config Entry."""
    bridge: DomintellBridge = config_entry.runtime_data
    api: DomintellGateway = bridge.api
    controller = api.variables

    @callback
    def async_add_entity(event_type: EventType, resource) -> None:
        """Add entity from Domintell resource."""
        # pylint: disable=unused-argument
        if not module_found(bridge.api, resource):
            return


        if resource.is_bool_status == False and resource.is_master_only == False:
            async_add_entities([DomintellVariable(bridge, controller, resource)])

    # Add all current items in controller
    for item in controller:
        async_add_entity(EventType.RESOURCE_ADDED, item)

    # Register listener for new items only
    config_entry.async_on_unload(
        controller.subscribe(async_add_entity, event_filter=EventType.RESOURCE_ADDED)
    )

    # Tuner frequency of the outputs of a DAMPLI01 (not of the groups)
    sound_controller = api.media_players

    @callback
    def async_add_frequency(event_type: EventType, resource) -> None:
        """Add the radio frequency entity of a sound output."""
        # pylint: disable=unused-argument
        if resource.module_type == "MEM":
            return
        if not module_found(bridge.api, resource):
            return

        async_add_entities([DomintellRadioFrequency(bridge, sound_controller, resource)])

    for item in sound_controller:
        async_add_frequency(EventType.RESOURCE_ADDED, item)

    config_entry.async_on_unload(
        sound_controller.subscribe(
            async_add_frequency, event_filter=EventType.RESOURCE_ADDED
        )
    )


class DomintellVariable(DomintellEntity, NumberEntity):
    """Representation of a Domintell Variable."""

    def __init__(
        self, bridge: DomintellBridge, controller: VariablesController, resource
    ):
        """Initialize a Domintell variable."""
        self._bridge = bridge
        self._api = bridge.api
        self._controller = controller
        self._resource = resource
        self._logger = bridge.logger

        self._name = self._resource.io_name
        self._attr_has_entity_name = True
        self._attr_should_poll = False
        self._attr_assumed_state = False

        module = self._api.modules.get_module_of_io(self._resource.id)
        device_id = f"{self._bridge.config_entry.unique_id}_{module.id}"
        self._attr_unique_id = f"{device_id}_{resource.id}"

        # Variables are attached to the bridge
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, device_id)},
        )

        if self._resource.is_read_only:
            self._attr_entity_category = EntityCategory.DIAGNOSTIC
        else:
            self._attr_entity_category = EntityCategory.CONFIG

        self._attr_mode = NumberMode.AUTO
        self._attr_native_step = 1
        range_start, range_end = self._resource.state_range
        self._attr_native_min_value = range_start
        self._attr_native_max_value = range_end

    @property
    def name(self) -> str:
        """Return the display name of this variable."""
        return self._name

    @property
    def native_value(self) -> int | None:
        """Return the number value."""
        return self._resource.state

    async def async_set_native_value(self, value: float) -> None:
        """Change to new number value."""

        data: int = round(value)
        await self._resource.set_value(data)

    @callback
    def _handle_event(self, event_type: EventType, resource) -> None:
        """Handle status event for this resource."""
        # pylint: disable=unused-argument

        if event_type == EventType.RESOURCE_DELETED:
            entity_reg = er.async_get(self.hass)
            entity_reg.async_remove(self.entity_id)
            return

        if event_type == EventType.RESOURCE_UPDATED:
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


class DomintellRadioFrequency(DomintellEntity, NumberEntity):
    """Tuner frequency of a DAMPLI01 output, 87.5 to 108 MHz.

    Known even when the source is an AUX input (last frequency of the tuner),
    so it can be set before switching to the tuner.
    """

    _attr_translation_key = "radio_frequency"
    _attr_native_unit_of_measurement = UnitOfFrequency.MEGAHERTZ
    _attr_native_min_value = SOUND_FREQUENCY_RANGE[0]
    _attr_native_max_value = SOUND_FREQUENCY_RANGE[1]
    _attr_native_step = SOUND_FREQUENCY_STEP
    _attr_mode = NumberMode.BOX

    def __init__(
        self, bridge: DomintellBridge, controller: MediaPlayersController, resource
    ):
        """Initialize the radio frequency of a sound output."""
        self._bridge = bridge
        self._api = bridge.api
        self._controller = controller
        self._resource = resource
        self._logger = bridge.logger

        self._attr_has_entity_name = True
        self._attr_should_poll = False
        self._attr_translation_placeholders = {"output": self._resource.io_name}

        module = self._api.modules.get_module_of_io(self._resource.id)
        device_id = f"{self._bridge.config_entry.unique_id}_{module.id}"
        self._attr_unique_id = f"{device_id}_{resource.id}_frequency"
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, device_id)})

    @property
    def native_value(self) -> float | None:
        """Return the tuner frequency in MHz (None before version 5 of the module)."""
        return self._resource.state.frequency

    async def async_set_native_value(self, value: float) -> None:
        """Set the tuner frequency (the entity range limits it to the FM band)."""
        await self._resource.set_frequency(round(value, 2))

    @callback
    def _handle_event(self, event_type: EventType, resource) -> None:
        """Handle status event for this resource."""
        # pylint: disable=unused-argument

        if event_type == EventType.RESOURCE_DELETED:
            entity_reg = er.async_get(self.hass)
            entity_reg.async_remove(self.entity_id)
            return

        if event_type == EventType.RESOURCE_UPDATED:
            self.async_write_ha_state()

    async def async_added_to_hass(self) -> None:
        """Call when entity is added."""
        await super().async_added_to_hass()

        self.async_on_remove(
            self._controller.subscribe(
                self._handle_event,
                self._resource.id,
                (EventType.RESOURCE_UPDATED, EventType.RESOURCE_DELETED),
            )
        )
