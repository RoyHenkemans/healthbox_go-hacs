"""Manual ventilation fan entity for Renson Healthbox Go."""

from __future__ import annotations

from homeassistant.components.fan import FanEntity, FanEntityFeature

from .const import (
    API_TO_PROFILE,
    BOOST_PRESET,
    DEFAULT_MANUAL_DURATION,
    MAX_MANUAL_PERCENTAGE,
    PROFILE_TO_API,
    parse_manual_duration,
)
from .entity import HealthboxGoEntity
from .helpers import boost_active, current_ventilation, normal_ventilation, room_value


async def async_setup_entry(hass, entry, async_add_entities) -> None:
    async_add_entities([HealthboxGoFan(entry.runtime_data)])


class HealthboxGoFan(HealthboxGoEntity, FanEntity):
    """Represent the temporary/manual ventilation control."""

    _attr_translation_key = "manual_ventilation"
    _attr_supported_features = (
        FanEntityFeature.SET_SPEED
        | FanEntityFeature.PRESET_MODE
        | FanEntityFeature.TURN_ON
        | FanEntityFeature.TURN_OFF
    )
    _attr_speed_count = 91
    _attr_preset_modes = [*PROFILE_TO_API, BOOST_PRESET]

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator, "manual_ventilation")

    @property
    def is_on(self) -> bool:
        return bool(room_value(self.data, "boost", "enable", default=False))

    @property
    def percentage(self) -> int | None:
        if self.is_on:
            value = room_value(self.data, "boost", "level")
        else:
            value = current_ventilation(self.data)
        try:
            return max(0, min(100, round(float(value))))
        except (TypeError, ValueError):
            return None

    @property
    def preset_mode(self) -> str | None:
        """Return Boost while active, otherwise the automatic profile or no preset."""
        if boost_active(self.data):
            return BOOST_PRESET
        if self.is_on:
            return None
        return API_TO_PROFILE.get(room_value(self.data, "profile"))

    async def async_turn_on(
        self,
        percentage: int | None = None,
        preset_mode: str | None = None,
        **kwargs,
    ) -> None:
        if preset_mode is not None:
            await self.async_set_preset_mode(preset_mode)
            return
        if percentage is None:
            percentage = round(normal_ventilation(self.data) or 30)
        # Normal manual ventilation uses the device default when valid.
        # Never pass an indefinite, invalid or excessive timeout.
        try:
            duration = parse_manual_duration(
                room_value(self.data, "boost", "default_timeout")
            )
        except ValueError:
            duration = DEFAULT_MANUAL_DURATION
        if percentage > 100:
            percentage = min(percentage, MAX_MANUAL_PERCENTAGE)
            duration = DEFAULT_MANUAL_DURATION
        await self.coordinator.async_write(
            self.coordinator.api.set_manual_override, percentage, duration
        )

    async def async_set_percentage(self, percentage: int) -> None:
        if percentage == 0:
            await self.async_turn_off()
            return
        await self.async_turn_on(percentage=max(10, percentage))

    async def async_turn_off(self, **kwargs) -> None:
        await self.coordinator.async_write(self.coordinator.api.stop_manual_override)

    async def async_set_preset_mode(self, preset_mode: str) -> None:
        """Activate boost or return to an automatic ventilation profile."""
        if preset_mode == BOOST_PRESET:
            await self.coordinator.async_write(
                self.coordinator.api.set_manual_override,
                MAX_MANUAL_PERCENTAGE,
                DEFAULT_MANUAL_DURATION,
            )
            return
        if self.is_on:
            await self.coordinator.api.stop_manual_override()
        await self.coordinator.async_write(
            self.coordinator.api.set_profile, PROFILE_TO_API[preset_mode]
        )
