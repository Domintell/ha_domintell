import copy

from .base import BaseController
from .events import ResourceTypes, EventType
from ..iotypes import SoundState


class MediaPlayersController(BaseController):
    """Controller holding and managing Domintell sound outputs (DAMPLI01)."""

    item_type = ResourceTypes.MEDIA_PLAYER

    async def _handle_event(
        self, event_type: EventType, event_data: dict | None
    ) -> None:
        """Handle incoming event for this resource."""
        if event_data is None:
            return

        item_id = event_data["id"]

        if event_type == EventType.RESOURCE_UPDATED:
            my_io = self.get_io(item_id)
            if my_io is None:
                self._logger.warning(
                    f"Media players controller received update for unknown io {item_id}",
                )
                return

            previous_state = copy.deepcopy(my_io.state)
            data = event_data["data"]

            # From legacy LpStatus -> data = [volume:int, source:str, frequency:float|None]
            if len(data) == 3 and isinstance(data[0], int):
                my_io.state = SoundState(data[0], data[1], data[2])
            else:
                self._logger.warning(
                    f"Status for SoundIO has an incorrect format: data={data}"
                )

            self._logger.debug(f"---> Sound New state: {my_io.state}")

            if my_io.state == previous_state:
                return

        await super()._handle_event(event_type, event_data)
