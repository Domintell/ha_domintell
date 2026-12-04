"""Domintell event entities from Button resources."""

from __future__ import annotations


from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers import entity_registry as er
from homeassistant.components.event import (
    EventDeviceClass,
    EventEntity,
    EventEntityDescription,
)
import voluptuous as vol

from homeassistant.core import HomeAssistant, callback
from homeassistant.config_entries import ConfigEntry
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_platform
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .domintell_api import DomintellGateway
from .domintell_api.controllers.sensors import (
    ButtonController,
    MotionController,
)
from .domintell_api.controllers.events import EventType
from .domintell_api.iotypes import (
    PushState,
    GestureState,
    MotionState,
    LONG_PUSH_MIN_DURATION,
)
from .domintell_api.const import is_module_legacy
from .bridge import DomintellBridge
from .entity import DomintellEntity, module_found
from .device_action import async_execute_link, io_link_actions

from .const import (
    DOMAIN,
    CONF_DURATION,
    CONF_SUBTYPE,
    ATTR_LINK,
    LINK_SERVICE_TYPES,
    SERVICE_EXECUTE_LINK,
    BUTTON_EVENTS_TYPES,
    BUTTON_EVENT_PRESS_START,
    BUTTON_EVENT_PRESS_END,
    BUTTON_EVENT_SINGLE_PRESS,
    BUTTON_EVENT_LONG_PRESS_START,
    BUTTON_EVENT_LONG_PRESS_END,
    GESTURE_EVENTS_TYPES,
    MOTION_EVENTS_TYPES,
    SIMPLE_PRESS_EVENTS_TYPES,
    DOORBELL_EVENTS_TYPES,
    IR_CODE_EVENTS_TYPES,
)


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up button from Config Entry."""
    bridge: DomintellBridge = config_entry.runtime_data
    api: DomintellGateway = bridge.api
    controller = api.sensors.button

    @callback
    def async_add_entity(event_type: EventType, resource) -> None:
        """Add entity from Domintell resource."""
        # pylint: disable=unused-argument
        if not module_found(bridge.api, resource):
            return


        if resource.io_type == 2:  # TypeInputIo
            async_add_entities([DomintellButton(bridge, controller, resource)])
        if resource.io_type == 53:  # TypeInputTriggerIo
            async_add_entities([DomintellButton(bridge, controller, resource)])
        elif resource.io_type == 49:  # TypeGestureIo
            async_add_entities([DomintellGesture(bridge, controller, resource)])
        elif resource.io_type == 9:  # TypeIrIo
            async_add_entities([DomintellIrDetector(bridge, controller, resource)])
        else:
            return

    # Entity service: execute a link of the input ("By target" in the action editor)
    entity_platform.async_get_current_platform().async_register_entity_service(
        SERVICE_EXECUTE_LINK,
        {
            vol.Required(ATTR_LINK): vol.In(LINK_SERVICE_TYPES),
            vol.Optional(CONF_DURATION): vol.All(
                vol.Coerce(float), vol.Range(min=LONG_PUSH_MIN_DURATION)
            ),
        },
        "async_execute_link",
    )

    # Add all current items in controller
    for item in controller:
        async_add_entity(EventType.RESOURCE_ADDED, item)

    # register listener for new items only
    config_entry.async_on_unload(
        controller.subscribe(async_add_entity, event_filter=EventType.RESOURCE_ADDED)
    )


class DomintellEventEntity(DomintellEntity, EventEntity):
    """Domintell event entity whose links can be executed."""

    async def async_execute_link(self, link: str, duration: float | None = None) -> None:
        """Execute a link of the input (execute_link service)."""
        if not self._api.is_connected:
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="gateway_not_connected"
            )

        links = io_link_actions(self._resource)
        if links is None or link not in links[0]:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="action_link_not_found",
                translation_placeholders={"action": link, "subtype": self.entity_id},
            )

        await async_execute_link(self._resource, link, duration)


class DomintellButton(DomintellEventEntity):
    """Representation of a Domintell Button."""

    def __init__(self, bridge: DomintellBridge, controller: ButtonController, resource):
        """Initialize a Domintell button."""
        self._bridge = bridge
        self._api = bridge.api
        self._controller = controller
        self._resource = resource
        self._logger = bridge.logger

        self._name = self._resource.io_name
        self._attr_has_entity_name = True
        self._attr_translation_key = "button"  # translated event types
        self._attr_should_poll = False
        self._attr_assumed_state = False
        self._attr_device_class = EventDeviceClass.BUTTON

        # Visible: hidden entities are left out of the button triggers of HA 2026.12
        # (device or area target).

        module = self._api.modules.get_module_of_io(self._resource.id)
        device_id = f"{self._bridge.config_entry.unique_id}_{module.id}"
        self._attr_unique_id = f"{device_id}_{resource.id}"

        # The short / long push is only known when the gateway sends newGen
        # statuses: a legacy module without DNET only sends PRESSED / RELEASED.
        # The long push support is a setting of the input that the APPINFO only
        # shows when a long push link exists (PUSH=LONG): any input may send it.
        self._long_push = (
            self._resource.io_type == 2  # TypeInputIo
            and (
                not is_module_legacy(self._resource.module_type)
                or len(self._api.modules.get_modules_dnet()) > 0
            )
        )

        if self._resource.io_type == 53 and self._resource.module_type == "DST":
            # Doorstation
            self._attr_device_class = EventDeviceClass.DOORBELL
            self._attr_event_types = DOORBELL_EVENTS_TYPES
        elif self._long_push:
            self._attr_event_types = BUTTON_EVENTS_TYPES
        else:
            self._attr_event_types = SIMPLE_PRESS_EVENTS_TYPES

        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, device_id)},
        )

    @property
    def name(self) -> str:
        """Return the display name of this button."""
        return self._name

    @callback
    def _handle_event(self, event_type: EventType, resource) -> None:
        """Handle status event for this resource (or it's parent)."""

        if event_type == EventType.RESOURCE_DELETED:
            entity_reg = er.async_get(self.hass)
            entity_reg.async_remove(self.entity_id)
            return

        if event_type == EventType.RESOURCE_UPDATED:
            self._logger.debug("Received status update for %s", self.entity_id)
            if self.device_class == EventDeviceClass.DOORBELL:
                match resource.state:
                    case PushState.START_SHORT_PUSH:
                        value = "ring"
                    case PushState.END_SHORT_PUSH:
                        value = "end_short_push"
                    case _:
                        return
            else:
                match resource.state:
                    case PushState.START_SHORT_PUSH | PushState.PRESSED:
                        value = BUTTON_EVENT_PRESS_START
                    case PushState.END_SHORT_PUSH:
                        # With long push managed, this status means "short push"
                        value = (
                            BUTTON_EVENT_SINGLE_PRESS
                            if self._long_push
                            else BUTTON_EVENT_PRESS_END
                        )
                    case PushState.RELEASED:
                        value = BUTTON_EVENT_PRESS_END
                    case PushState.START_LONG_PUSH:
                        value = BUTTON_EVENT_LONG_PRESS_START
                    case PushState.END_LONG_PUSH:
                        value = BUTTON_EVENT_LONG_PRESS_END
                    case _:
                        return

            if value not in self.event_types:
                # Status not expected for this button configuration (ie: long
                # push status while PUSH=SHORT): _trigger_event would raise
                self._logger.debug(
                    "Event %s not declared for %s, ignored", value, self.entity_id
                )
                return

            self._trigger_event(value)
            self.async_write_ha_state()

    async def async_added_to_hass(self) -> None:
        """Call when entity is added."""
        await super().async_added_to_hass()

        # Older versions hid button events by default: show them again,
        # unless the user hid them.
        if self.registry_entry and self.registry_entry.hidden_by == er.RegistryEntryHider.INTEGRATION:
            er.async_get(self.hass).async_update_entity(self.entity_id, hidden_by=None)

        # Add value_changed callbacks.
        self.async_on_remove(
            self._controller.subscribe(
                self._handle_event,
                self._resource.id,
                (EventType.RESOURCE_UPDATED, EventType.RESOURCE_DELETED),
            )
        )


class DomintellGesture(DomintellEventEntity):
    """Representation of a Domintell Gesture."""

    def __init__(self, bridge: DomintellBridge, controller: ButtonController, resource):
        """Initialize a Domintell gesture."""
        self._bridge = bridge
        self._api = bridge.api
        self._controller = controller
        self._resource = resource
        self._logger = bridge.logger

        self._name = self._resource.io_name
        self._attr_has_entity_name = True
        self._attr_translation_key = "gesture"  # translated event types
        self._attr_should_poll = False
        self._attr_assumed_state = False
        self._attr_device_class = EventDeviceClass.BUTTON
        self._attr_event_types = GESTURE_EVENTS_TYPES

        # Visible, like the buttons: hidden entities are left out of the
        # "By target" selector of the action editor (execute_link service).

        module = self._api.modules.get_module_of_io(self._resource.id)
        device_id = f"{self._bridge.config_entry.unique_id}_{module.id}"
        self._attr_unique_id = f"{device_id}_{resource.id}"

        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, device_id)},
        )

    @property
    def name(self) -> str:
        """Return the display name of this button."""
        return self._name

    @callback
    def _handle_event(self, event_type: EventType, resource) -> None:
        """Handle status event for this resource (or it's parent)."""

        if event_type == EventType.RESOURCE_DELETED:
            entity_reg = er.async_get(self.hass)
            entity_reg.async_remove(self.entity_id)
            return

        if event_type == EventType.RESOURCE_UPDATED:
            match resource.state:
                # case GestureState.GESTURE_NONE:
                #     value = "no_gesture"
                # case GestureState.GESTURE_RIGHT:
                #     value = "gesture_right"
                # case GestureState.GESTURE_LEFT:
                #     value = "gesture_left"
                case GestureState.GESTURE_UP:
                    value = "gesture_up"
                case GestureState.GESTURE_DOWN:
                    value = "gesture_down"
                # case GestureState.GESTURE_PUSH:
                #     value = "gesture_push"
                case GestureState.UNKNOWN:
                    value = "unknown"
                    return
                case _:
                    value = "unknown"
                    return

            self._trigger_event(value)
            self.async_write_ha_state()

    async def async_added_to_hass(self) -> None:
        """Call when entity is added."""
        await super().async_added_to_hass()

        # Older versions hid gesture events by default: show them again,
        # unless the user hid them.
        if self.registry_entry and self.registry_entry.hidden_by == er.RegistryEntryHider.INTEGRATION:
            er.async_get(self.hass).async_update_entity(self.entity_id, hidden_by=None)

        # Add value_changed callbacks.
        self.async_on_remove(
            self._controller.subscribe(
                self._handle_event,
                self._resource.id,
                (EventType.RESOURCE_UPDATED, EventType.RESOURCE_DELETED),
            )
        )


class DomintellMotion(DomintellEventEntity):
    """Representation of a Domintell Motion detector."""

    def __init__(self, bridge: DomintellBridge, controller: MotionController, resource):
        """Initialize a Domintell motion detector."""
        self._bridge = bridge
        self._api = bridge.api
        self._controller = controller
        self._resource = resource
        self._logger = bridge.logger

        self._name = self._resource.io_name
        self._attr_has_entity_name = True
        self._attr_translation_key = "motion"  # translated event types
        self._attr_should_poll = False
        self._attr_assumed_state = False
        self._attr_device_class = EventDeviceClass.MOTION
        self._attr_event_types = MOTION_EVENTS_TYPES

        # By default motion events must be not visible
        self._attr_entity_registry_visible_default = False

        module = self._api.modules.get_module_of_io(self._resource.id)
        device_id = f"{self._bridge.config_entry.unique_id}_{module.id}"
        self._attr_unique_id = f"{device_id}_{resource.id}"

        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, device_id)},
        )

    @property
    def name(self) -> str:
        """Return the display name of this button."""
        return self._name

    @callback
    def _handle_event(self, event_type: EventType, resource) -> None:
        """Handle status event for this resource (or it's parent)."""

        if event_type == EventType.RESOURCE_DELETED:
            entity_reg = er.async_get(self.hass)
            entity_reg.async_remove(self.entity_id)
            return

        if event_type == EventType.RESOURCE_UPDATED:
            # First status after startup: it is the current state, not a detection
            if resource.previous_state == MotionState.UNKNOWN:
                return

            match resource.state:
                case MotionState.START_DETECTION:
                    value = "start_detection"
                case MotionState.END_DETECTION:
                    value = "end_detection"
                case MotionState.UNKNOWN:
                    value = "unknown"
                    return

            self._trigger_event(value)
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


class DomintellIrDetector(DomintellEventEntity):
    """Representation of a Domintell IR detector."""

    def __init__(self, bridge: DomintellBridge, controller: ButtonController, resource):
        """Initialize a Domintell IR detector."""
        self._bridge = bridge
        self._api = bridge.api
        self._controller = controller
        self._resource = resource
        self._logger = bridge.logger

        self._name = self._resource.io_name
        self._attr_has_entity_name = True
        self._attr_translation_key = "ir_detector"  # translated event types
        self._attr_should_poll = False
        self._attr_assumed_state = False
        self._attr_device_class = EventDeviceClass.BUTTON
        self._attr_event_types = IR_CODE_EVENTS_TYPES

        # By default IR detector events must be not visible
        self._attr_entity_registry_visible_default = False

        module = self._api.modules.get_module_of_io(self._resource.id)
        device_id = f"{self._bridge.config_entry.unique_id}_{module.id}"
        self._attr_unique_id = f"{device_id}_{resource.id}"

        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, device_id)},
        )

    @property
    def name(self) -> str:
        """Return the display name of this button."""
        return self._name

    @callback
    def _handle_event(self, event_type: EventType, resource) -> None:
        """Handle status event for this resource (or it's parent)."""

        if event_type == EventType.RESOURCE_DELETED:
            entity_reg = er.async_get(self.hass)
            entity_reg.async_remove(self.entity_id)
            return

        if event_type == EventType.RESOURCE_UPDATED:
            if resource.key == 0 or resource.state == PushState.UNKNOWN:
                return
            # Note: Type of press (short, long) not handled
            value = IR_CODE_EVENTS_TYPES[resource.key]
            self._trigger_event(value)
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
