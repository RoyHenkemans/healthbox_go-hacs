"""Regression tests for humidity and boost automation states."""

from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

pytest.importorskip("homeassistant")

from custom_components.healthbox_go.const import MANUAL_DURATIONS, parse_manual_duration
from custom_components.healthbox_go.fan import HealthboxGoFan
from custom_components.healthbox_go.number import HealthboxManualVentilationNumber
from custom_components.healthbox_go.select import HealthboxManualDurationSelect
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
    entry = SimpleNamespace(runtime_data=coordinator, options={})
    fan = HealthboxGoFan(entry)
    assert "Boost" in fan.preset_modes
    await fan.async_set_preset_mode("Boost")
    coordinator.async_write.assert_awaited_once_with(api.set_manual_override, 200, 900)

    coordinator.data["room"]["boost"].update(enable=True, level=200)
    assert fan.preset_mode == "Boost"
    assert fan.percentage == 100

    coordinator.async_write.reset_mock()
    await fan.async_turn_off()
    coordinator.async_write.assert_awaited_once_with(api.stop_manual_override)

@pytest.mark.asyncio
async def test_manual_number_uses_actual_level_and_per_device_duration():
    api = SimpleNamespace(set_manual_override=AsyncMock())
    coordinator = SimpleNamespace(
        info=SimpleNamespace(serial="a", model="Healthbox Go", name="Bathroom",
                             firmware=None, pcb_version=None),
        data={"room": {"boost": {"enable": False, "default_level": 100}}},
        api=api, async_write=AsyncMock(),
    )
    entry = SimpleNamespace(runtime_data=coordinator, options={})
    number = HealthboxManualVentilationNumber(entry)
    assert number.native_max_value == 200
    assert number.native_value == 100
    await number.async_set_native_value(150)
    coordinator.async_write.assert_awaited_once_with(api.set_manual_override, 150, 900)

    entry.options = {"manual_duration": 7200}
    coordinator.data["room"]["boost"].update(enable=True, level=150)
    assert number.native_value == 150
    coordinator.async_write.reset_mock()
    await number.async_set_native_value(200)
    coordinator.async_write.assert_awaited_once_with(api.set_manual_override, 200, 7200)

    coordinator.async_write.reset_mock()
    with pytest.raises(ValueError):
        await number.async_set_native_value(201)
    coordinator.async_write.assert_not_awaited()

@pytest.mark.asyncio
async def test_duration_selection_only_changes_own_entry():
    coordinator = SimpleNamespace(
        info=SimpleNamespace(serial="a", model="Healthbox Go", name="Bathroom",
                             firmware=None, pcb_version=None),
        data={}, async_write=AsyncMock(),
    )
    entry = SimpleNamespace(runtime_data=coordinator, options={})
    other = SimpleNamespace(runtime_data=coordinator, options={})
    selector = HealthboxManualDurationSelect(entry)
    assert selector.current_option == "15 min"

    def update_entry(target, *, options):
        target.options = options

    selector.hass = SimpleNamespace(
        config_entries=SimpleNamespace(async_update_entry=Mock(side_effect=update_entry))
    )
    selector.async_write_ha_state = Mock()
    await selector.async_select_option("12 h")
    assert entry.options["manual_duration"] == 43200
    assert selector.current_option == "12 h"
    assert other.options == {}
    coordinator.async_write.assert_not_awaited()
