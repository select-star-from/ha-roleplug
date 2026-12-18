"""Offline fake plugs and power sensors for the tests.

A fake plug is a real Home Assistant switch (or light) entity with nothing
behind it: turning it on just sets it on, like a real plug would. Home
Assistant's own switch and light services drive it, exactly as in a live
system. Nothing leaves the test.
"""

from typing import Any

from homeassistant.components.light import ColorMode, LightEntity
from homeassistant.components.switch import SwitchEntity
from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.common import setup_test_component_platform

PLUG_A = "switch.plug_a"
PLUG_B = "switch.plug_b"
PLUG_C = "switch.plug_c"
LIGHT_PLUG = "light.tree"
POWER_SENSOR = "sensor.plug_a_power"
OTHER_POWER_SENSOR = "sensor.plug_c_power"

TURN_ON = "turn_on"
TURN_OFF = "turn_off"
WATTS = "W"
POWER_ATTRIBUTES = {"unit_of_measurement": WATTS, "device_class": "power"}
TEST_PLATFORM = "test"
"""The name Home Assistant's test harness gives platforms it sets up from a list of entities."""

SwitchedLog = list[tuple[str, str]]
"""Every (service, plug) the fake plugs received, in order: ("turn_on", "light.tree")."""


class FakePlugMixin:
    """What both kinds of fake plug share."""

    _attr_should_poll = False

    def setup_fake(self, entity_id: str, switched_log: SwitchedLog) -> None:
        self.entity_id = entity_id
        self._attr_unique_id = entity_id
        self._attr_is_on = False
        self.switched_log = switched_log

    async def async_turn_on(self, **kwargs: Any) -> None:
        self.switched_log.append((TURN_ON, self.entity_id))
        self._attr_is_on = True
        self.async_write_ha_state()

    async def async_turn_off(self, **kwargs: Any) -> None:
        self.switched_log.append((TURN_OFF, self.entity_id))
        self._attr_is_on = False
        self.async_write_ha_state()


class FakeSwitchPlug(FakePlugMixin, SwitchEntity):
    def __init__(self, entity_id: str, switched_log: SwitchedLog) -> None:
        self.setup_fake(entity_id, switched_log)


class FakeLightPlug(FakePlugMixin, LightEntity):
    _attr_color_mode = ColorMode.ONOFF
    _attr_supported_color_modes = {ColorMode.ONOFF}

    def __init__(self, entity_id: str, switched_log: SwitchedLog) -> None:
        self.setup_fake(entity_id, switched_log)


async def add_fake_plugs(hass: HomeAssistant, *plugs: str) -> SwitchedLog:
    """Create the plugs, all off. Returns the log of everything they are told to do."""
    switched_log: SwitchedLog = []
    switch_plugs = [FakeSwitchPlug(plug, switched_log) for plug in plugs if plug.startswith("switch.")]
    light_plugs = [FakeLightPlug(plug, switched_log) for plug in plugs if plug.startswith("light.")]
    for kind, fakes in (("switch", switch_plugs), ("light", light_plugs)):
        setup_test_component_platform(hass, kind, fakes)
        assert await async_setup_component(hass, kind, {kind: {"platform": TEST_PLATFORM}})
    await hass.async_block_till_done()
    return switched_log


async def set_plug(hass: HomeAssistant, plug: str, state: str) -> None:
    """Someone pressed the plug's own button, or it went offline (STATE_UNAVAILABLE)."""
    hass.states.async_set(plug, state)
    await hass.async_block_till_done()


async def unplug(hass: HomeAssistant, plug: str) -> None:
    await set_plug(hass, plug, STATE_UNAVAILABLE)


async def set_power(hass: HomeAssistant, sensor: str, watts: float | str) -> None:
    hass.states.async_set(sensor, str(watts), POWER_ATTRIBUTES)
    await hass.async_block_till_done()
