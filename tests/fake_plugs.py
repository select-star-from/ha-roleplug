"""Offline fake plugs and power sensors for the tests.

A fake plug is a real Home Assistant switch (or light) entity with nothing
behind it: turning it on just sets it on, like a real plug would. Home
Assistant's own switch and light services drive it, exactly as in a live
system. Nothing leaves the test.
"""

from typing import Any

from homeassistant.components.light import (
    ColorMode,
    LightEntity,
    LightEntityFeature,
    LightServiceArgument,
)
from homeassistant.components.switch import SwitchEntity
from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component
from pytest_homeassistant.common import setup_test_component_platform

PLUG_A = "switch.plug_a"
PLUG_B = "switch.plug_b"
PLUG_C = "switch.plug_c"
LIGHT_PLUG = "light.tree"
DIMMER = "light.dimmer_a"
OTHER_DIMMER = "light.dimmer_b"
POWER_SENSOR = "sensor.plug_a_power"
OTHER_POWER_SENSOR = "sensor.plug_c_power"

TURN_ON = "turn_on"
TURN_OFF = "turn_off"
WATTS = "W"
FULL = 255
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


class FakeDimmer(FakeLightPlug):
    """Comes on at the level it had last, as many dimmers do. Remembers how long it was asked to fade."""

    _attr_color_mode = ColorMode.BRIGHTNESS
    _attr_supported_color_modes = {ColorMode.BRIGHTNESS}
    _attr_supported_features = LightEntityFeature.TRANSITION
    _attr_brightness = FULL
    fades: list[float | None]

    def __init__(self, entity_id: str, switched_log: SwitchedLog) -> None:
        super().__init__(entity_id, switched_log)
        self.fades = []

    async def async_turn_on(self, **kwargs: Any) -> None:
        self.fades.append(kwargs.get(LightServiceArgument.TRANSITION))
        self._attr_brightness = kwargs.get(LightServiceArgument.BRIGHTNESS, self._attr_brightness)
        await super().async_turn_on(**kwargs)

    async def async_turn_off(self, **kwargs: Any) -> None:
        self.fades.append(kwargs.get(LightServiceArgument.TRANSITION))
        await super().async_turn_off(**kwargs)

    async def dim_by_hand(self, brightness: int) -> None:
        """With its own button, or its maker's app."""
        self._attr_is_on, self._attr_brightness = True, brightness
        self.async_write_ha_state()
        await self.hass.async_block_till_done()

    async def go_offline(self) -> None:
        self._attr_available = False
        self.async_write_ha_state()
        await self.hass.async_block_till_done()


async def add_fake_dimmers(hass: HomeAssistant, *plugs: str) -> list[FakeDimmer]:
    """Create plugs that can dim, all off. Instead of add_fake_plugs, for tests about dimming.
    A plug that isn't called a dimmer is a light that only turns on and off."""
    fakes = [(FakeDimmer if "dimmer" in plug else FakeLightPlug)(plug, []) for plug in plugs]
    setup_test_component_platform(hass, "light", fakes)
    assert await async_setup_component(hass, "light", {"light": {"platform": TEST_PLATFORM}})
    await hass.async_block_till_done()
    return fakes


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
