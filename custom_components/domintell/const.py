"""Constants of the Domintell component."""

from homeassistant.const import Platform

DOMAIN = "domintell"
ATTR_DOMINTELL_EVENT = "domintell_event"
ATTR_DEVICE = "device"

DOMINTELL_OUI = "CC43E3"
PLATFORMS = [
    Platform.SWITCH,
    Platform.BUTTON,
    Platform.COVER,
    Platform.FAN,
    Platform.LIGHT,
    Platform.MEDIA_PLAYER,
    Platform.SENSOR,
    Platform.BINARY_SENSOR,
    Platform.EVENT,
    Platform.SCENE,
    Platform.CLIMATE,
    Platform.NUMBER,
]

CONF_MODULE_TYPE = "module_type"
CONF_MODULE_SN = "module_serial_number"

# Standard event types of the button device class (homeassistant.components.event
# ButtonEventType, HA 2026.12). Plain strings: the enum does not exist before.
# They are used by the HA triggers "button.pressed", "button.held" and
# "button.hold_ended".
BUTTON_EVENT_PRESS_START = "press_start"
BUTTON_EVENT_PRESS_END = "press_end"
BUTTON_EVENT_SINGLE_PRESS = "single_press"
BUTTON_EVENT_LONG_PRESS_START = "long_press_start"
BUTTON_EVENT_LONG_PRESS_END = "long_press_end"

# Button that only sends the edges of the push: short push only (NOLINK,
# PUSH=SHORT, TypeInputTriggerIo) or legacy module without DNET (statuses
# PRESSED / RELEASED only)
SIMPLE_PRESS_EVENTS_TYPES = [
    BUTTON_EVENT_PRESS_START,
    BUTTON_EVENT_PRESS_END,
]

# Button with short and long push (PUSH=LONG / 2)
BUTTON_EVENTS_TYPES = [
    BUTTON_EVENT_PRESS_START,
    BUTTON_EVENT_PRESS_END,
    BUTTON_EVENT_SINGLE_PRESS,
    BUTTON_EVENT_LONG_PRESS_START,
    BUTTON_EVENT_LONG_PRESS_END,
]

# Doorstation (DST): a doorbell event entity must offer the standard "ring" type,
# sent at the start of the push instead of "start_short_push" (HA 2027.4)
DOORBELL_EVENTS_TYPES = [
    "ring",
    "end_short_push",
]

BUTTON_DEVICE_TRIGGERS_TYPES = [
    "press",
    "short_press",
    "long_press",
]

SIMPLE_PRESS_DEVICE_TRIGGERS_TYPES = [
    "short_press",
]

GESTURE_EVENTS_TYPES = [
    # "gesture_right",
    # "gesture_left",
    "gesture_up",
    "gesture_down",
    # "gesture_push",
]

MOTION_EVENTS_TYPES = [
    "start_detection",
    "end_detection",
]


# Device actions: execute the links programmed on an input in the Domintell
# configuration (the gateway simulates a push)
BUTTON_DEVICE_ACTIONS_SHORT_TYPES = ["short_press"]  # PUSH=SHORT
BUTTON_DEVICE_ACTIONS_LONG_TYPES = ["short_press", "long_press"]  # PUSH=LONG
MOTION_DEVICE_ACTIONS_TYPES = ["start_detection", "end_detection"]
GESTURE_DEVICE_ACTIONS_TYPES = [
    # Not yet supported by the DTSC05 firmware
    # "gesture_right",
    # "gesture_left",
    "gesture_up",
    "gesture_down",
    # "gesture_push",
]
CONF_DURATION = "duration"

# Entity service of the event entities: execute a link of the input
SERVICE_EXECUTE_LINK = "execute_link"
ATTR_LINK = "link"
LINK_SERVICE_TYPES = ["short_press", "long_press", "gesture_up", "gesture_down"]
# Same for the motion detectors (binary sensors)
SERVICE_EXECUTE_DETECTOR_LINK = "execute_detector_link"
DETECTOR_LINK_SERVICE_TYPES = ["start_detection", "end_detection"]


IR_CODE_EVENTS_TYPES = ["no_key"] + [f"key_{i:02d}" for i in range(1, 33)]


CONF_SUBTYPE = "subtype"

BRIDGES_LIST = ("DGQG02", "DGQG03", "DGQG04", "DGQG05", "DNET01", "DNET02")
DEFAULT_BRIDGE = "DGQG04"
