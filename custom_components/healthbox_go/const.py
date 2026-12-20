"""Constants for the Renson Healthbox Go integration."""

from datetime import timedelta

DOMAIN = "healthbox_go"
CONF_HOST = "host"

PLATFORMS = [
    "binary_sensor",
    "button",
    "fan",
    "number",
    "select",
    "sensor",
    "switch",
    "time",
]

DEFAULT_SCAN_INTERVAL = timedelta(seconds=15)
REQUEST_TIMEOUT = 10

MAX_MANUAL_PERCENTAGE = 200
BOOST_PRESET = "Boost"
CONF_MANUAL_DURATION = "manual_duration"
DEFAULT_MANUAL_DURATION = 15 * 60
MAX_MANUAL_DURATION = 12 * 60 * 60
MANUAL_DURATIONS = (
    *range(5 * 60, 60 * 60 + 1, 5 * 60),
    *range(2 * 60 * 60, MAX_MANUAL_DURATION + 1, 60 * 60),
)


def parse_manual_duration(value: object) -> int:
    """Require one of the finite duration options in seconds."""
    if isinstance(value, str) and value.isdecimal():
        value = int(value)
    if type(value) is not int or value not in MANUAL_DURATIONS:
        raise ValueError("Duration must be 5–60 minutes in 5-minute steps or 1–12 hours in hourly steps")
    return value


def configured_manual_duration(options: dict) -> int:
    """Get the validated HA override duration, defaulting to 15 minutes."""
    try:
        return parse_manual_duration(options.get(CONF_MANUAL_DURATION))
    except ValueError:
        return DEFAULT_MANUAL_DURATION


MANUAL_DURATION_OPTIONS = {
    (f"{duration // 60} min" if duration < 3600 else f"{duration // 3600} h"): duration
    for duration in MANUAL_DURATIONS
}
DURATION_TO_OPTION = {duration: label for label, duration in MANUAL_DURATION_OPTIONS.items()}

PROFILE_TO_API = {"Eco": 0, "Health": 1, "Intensive": 2}
API_TO_PROFILE = {value: key for key, value in PROFILE_TO_API.items()}
RH_TO_API = {"Low": 1, "Standard": 3, "High": 5}
API_TO_RH = {value: key for key, value in RH_TO_API.items()}

SCHEDULE_DAYS = (
    "monday",
    "tuesday",
    "wednesday",
    "thursday",
    "friday",
    "saturday",
    "sunday",
)

