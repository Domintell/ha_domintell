"""Creates Domintell media player entities (outputs of a DAMPLI01)."""

from __future__ import annotations

from homeassistant.components.media_player import (
    MediaPlayerDeviceClass,
    MediaPlayerEntity,
    MediaPlayerEntityFeature,
    MediaPlayerState,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .bridge import DomintellBridge
from .const import DOMAIN
from .domintell_api import DomintellGateway
from .domintell_api.controllers import MediaPlayersController
from .domintell_api.controllers.events import EventType
from .entity import DomintellEntity, module_found

# Volume step of volume up / down, in %
VOLUME_STEP = 5


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up media players from Config Entry."""
    bridge: DomintellBridge = config_entry.runtime_data
    api: DomintellGateway = bridge.api
    controller = api.media_players

    @callback
    def async_add_entity(event_type: EventType, resource) -> None:
        """Add entity from Domintell resource."""
        # pylint: disable=unused-argument
        if not module_found(bridge.api, resource):
            return

        async_add_entities([DomintellMediaPlayer(bridge, controller, resource)])

    # Add all current items in controller
    for item in controller:
        async_add_entity(EventType.RESOURCE_ADDED, item)

    # Register listener for new items only
    config_entry.async_on_unload(
        controller.subscribe(async_add_entity, event_filter=EventType.RESOURCE_ADDED)
    )


class DomintellMediaPlayer(DomintellEntity, MediaPlayerEntity):
    """Representation of a DAMPLI01 output, or of a group (MEM [SOUND]) of outputs.

    No on / off in the status: the output is off when its volume is 0 %.
    A group shows the state of its reference output and uses its configuration
    (maximum volume, sources).
    """

    _attr_device_class = MediaPlayerDeviceClass.SPEAKER
    _attr_supported_features = (
        MediaPlayerEntityFeature.VOLUME_SET
        | MediaPlayerEntityFeature.VOLUME_STEP
        | MediaPlayerEntityFeature.SELECT_SOURCE
        | MediaPlayerEntityFeature.TURN_ON
        | MediaPlayerEntityFeature.TURN_OFF
    )

    def __init__(
        self, bridge: DomintellBridge, controller: MediaPlayersController, resource
    ):
        """Initialize a Domintell media player."""
        self._bridge = bridge
        self._api = bridge.api
        self._controller = controller
        self._resource = resource
        self._logger = bridge.logger

        self._attr_name = self._resource.io_name
        self._attr_has_entity_name = True
        self._attr_should_poll = False
        self._attr_assumed_state = False
        self._attr_volume_step = VOLUME_STEP / 100

        module = self._api.modules.get_module_of_io(self._resource.id)
        device_id = f"{self._bridge.config_entry.unique_id}_{module.id}"
        self._attr_unique_id = f"{device_id}_{resource.id}"
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, device_id)})

        # Case of a group: state and configuration of the reference output
        self._status_ref_io = None
        if self._resource.module_type == "MEM" and self._resource.ref_io is not None:
            self._status_ref_io = self._api.modules.get_io(self._resource.ref_io)

    @property
    def _output(self):
        """Output holding the state and the configuration."""
        if self._resource.module_type == "MEM":
            return self._status_ref_io
        return self._resource

    @property
    def state(self) -> MediaPlayerState | None:
        """Return the state: off when the volume is 0 %."""
        if self._output is None:
            return None
        return MediaPlayerState.ON if self._output.is_on() else MediaPlayerState.OFF

    @property
    def volume_level(self) -> float | None:
        """Volume 0.0 to 1.0 (0.5 = 50 %)."""
        if self._output is None:
            return None
        return self._output.state.volume / 100

    @property
    def source_list(self) -> list[str] | None:
        """Names of the available sources (from GoldenGate)."""
        if self._output is None:
            return None
        return list(self._output.sources.values())

    @property
    def source(self) -> str | None:
        """Name of the current source."""
        if self._output is None or self._output.state.source is None:
            return None
        return self._output.sources.get(
            self._output.state.source, self._output.state.source
        )

    async def async_turn_on(self) -> None:
        """Turn on: back to the last volume level."""
        await self._resource.turn_on()

    async def async_turn_off(self) -> None:
        """Turn off: volume to 0 %."""
        await self._resource.turn_off()

    async def async_set_volume_level(self, volume: float) -> None:
        """Set the volume (limited to the maximum volume of the output)."""
        await self._resource.set_volume(round(volume * 100))

    async def async_volume_up(self) -> None:
        """Volume up by one step."""
        if self._output is None:
            return
        await self._resource.set_volume(self._output.state.volume + VOLUME_STEP)

    async def async_volume_down(self) -> None:
        """Volume down by one step."""
        if self._output is None:
            return
        await self._resource.set_volume(self._output.state.volume - VOLUME_STEP)

    async def async_select_source(self, source: str) -> None:
        """Select a source by its name."""
        if self._output is None:
            return
        for code, name in self._output.sources.items():
            if name == source:
                await self._resource.select_source(code)
                return
        self._logger.warning(f"Unknown source {source} for {self._resource.id}")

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

        if self._status_ref_io is not None:
            self.async_on_remove(
                self._controller.subscribe(
                    self._handle_event,
                    self._status_ref_io.id,
                    (EventType.RESOURCE_UPDATED,),
                )
            )
