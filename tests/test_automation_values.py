"""Regression tests for humidity and boost automation states."""

from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

pytest.importorskip("homeassistant")

from custom_components.healthbox_go.const import MANUAL_DURATIONS, parse_manual_duration
from custom_components.healthbox_go.fan import HealthboxGoFan
from custom_components.healthbox_go.helpers import boost_active, relative_humidity


def test_relative_humidity_uses_rh_not_ah():
    data = {"constellation": {"sensor": {
        "2": {"parameter": {"humidity": {"value": 12}}},
        "1": {"parameter": {"humidity": {"value": 75}}},
    }}}
    assert relative_humidity(data) == 75
    del data["constellation"]["sensor"]["1"]
    assert relative_humidity(data) is None


def test_boost_active():
    assert boost_active({"room": {"boost": {"enable": True, "level": 120}}}) is True
    assert boost_active({"room": {"boost": {"enable": True, "level": 100}}}) is False
    assert boost_active({"room": {"boost": {"enable": False, "level": 120}}}) is False
    assert boost_active({"room": {"boost": {"enable": True}}}) is None
    assert boost_active({}) is None

@pytest.mark.parametrize("duration", MANUAL_DURATIONS)
def test_valid_duration(duration):
    assert parse_manual_duration(duration) == duration
    assert parse_manual_duration(str(duration)) == duration


@pytest.mark.parametrize("duration", [None, 0, 60, 299, 901, 3900, 43201, 900.5, "invalid"])
def test_invalid_duration(duration):
    with pytest.raises(ValueError):
        parse_manual_duration(duration)

@pytest.mark.asyncio
async def test_fan_boost_preset_uses_bounded_default():
    api = SimpleNamespace(
        set_manual_override=AsyncMock(),
        stop_manual_override=AsyncMock(),
        set_profile=AsyncMock(),
    )
    coordinator = SimpleNamespace(
        info=SimpleNamespace(
            serial="test", model="Healthbox Go", name="Bathroom",
            firmware=None, pcb_version=None,
        ),
        data={"room": {"boost": {"enable": False, "default_timeout": 0}, "profile": 1}},
        api=api,
        async_write=AsyncMock(),
    )
    fan = HealthboxGoFan(coordinator)
    assert "Boost" in fan.preset_modes
    await fan.async_set_preset_mode("Boost")
    coordinator.async_write.assert_awaited_once_with(api.set_manual_override, 200, 900)

    coordinator.data["room"]["boost"].update(enable=True, level=200)
    assert fan.preset_mode == "Boost"
    assert fan.percentage == 100

    coordinator.async_write.reset_mock()
    await fan.async_turn_off()
    coordinator.async_write.assert_awaited_once_with(api.stop_manual_override)
