"""Tests for plug_details.py: maker, model, protocol and power monitoring of a plug."""

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry, entity_registry
from homeassistant.loader import async_get_integration
from pytest_homeassistant.common import MockConfigEntry

from custom_components.roleplug.plug_details import describe_plug

from .plug_devices import StripWithChildDevices, register_plug_with_sensors

OUTLET = "outlet_1"
DEPRECATION = "ChildDeviceEntry"
"""Home Assistant's warning names this when something is asked of a child device that it doesn't have."""
UNKNOWN_PLUG = "switch.not_registered"
NOTHING_KNOWN = {
    "device_id": None, "manufacturer": None, "model": None, "model_id": None, "protocol": None, "measures_power": False,
}


def register_plug(hass: HomeAssistant, integration: str, **device_fields) -> str:
    """A plug with no sensors, on a device of its own."""
    entry = MockConfigEntry(domain=integration)
    entry.add_to_hass(hass)
    device = device_registry.async_get(hass).async_get_or_create(
        config_entry_id=entry.entry_id, **{"identifiers": {(integration, "plug")}, **device_fields}
    )
    return entity_registry.async_get(hass).async_get_or_create(
        "switch", integration, "plug", device_id=device.id, config_entry=entry
    ).entity_id


async def test_gives_maker_model_and_protocol(hass: HomeAssistant):
    plug = register_plug(hass, "zwave_js", manufacturer="Zooz", model="ZEN04", model_id="7000")
    details = describe_plug(hass, plug)
    assert (details["manufacturer"], details["model"], details["model_id"]) == ("Zooz", "ZEN04", "7000")
    assert details["protocol"] == "Z-Wave"
    assert details["measures_power"] is False


async def test_a_zigbee2mqtt_plug_is_zigbee(hass: HomeAssistant):
    plug = register_plug(hass, "mqtt", identifiers={("mqtt", "zigbee2mqtt_0x00158d0001a2b3c4")})
    assert describe_plug(hass, plug)["protocol"] == "Zigbee"


async def test_a_plug_with_its_own_power_sensor_measures_power(hass: HomeAssistant):
    plug, _power, _energy = register_plug_with_sensors(hass, "plug_d")
    assert describe_plug(hass, plug)["measures_power"] is True


async def test_the_integrations_name_stands_in_for_an_unknown_protocol(hass: HomeAssistant):
    await async_get_integration(hass, "shelly")
    assert describe_plug(hass, register_plug(hass, "shelly"))["protocol"] == "Shelly"


async def test_an_integration_that_is_not_loaded_leaves_the_protocol_out(hass: HomeAssistant):
    assert describe_plug(hass, register_plug(hass, "some_plug_brand"))["protocol"] is None


async def test_nothing_is_known_about_a_plug_without_a_device(hass: HomeAssistant):
    assert describe_plug(hass, UNKNOWN_PLUG) == NOTHING_KNOWN


async def test_an_outlet_on_a_child_device_has_the_strips_maker_model_and_protocol(
    hass: HomeAssistant, caplog: pytest.LogCaptureFixture
):
    strip = StripWithChildDevices(hass, "zwave_js", manufacturer="Zooz", model="ZEN20", model_id="2000")
    details = describe_plug(hass, strip.add("switch", OUTLET, outlet=OUTLET))
    assert (details["manufacturer"], details["model"], details["model_id"]) == ("Zooz", "ZEN20", "2000")
    assert details["protocol"] == "Z-Wave"
    assert DEPRECATION not in caplog.text


@pytest.mark.parametrize(
    ("integration", "device_fields"),
    [
        ("some_hub", {"connections": {("zigbee", "00:15:8d:00:01:a2:b3:c4")}}),
        ("mqtt", {"identifiers": {("mqtt", "zigbee2mqtt_0x00158d0001a2b3c4")}}),
    ],
)
async def test_an_outlet_on_a_child_device_is_zigbee_if_its_strip_is(hass: HomeAssistant, integration, device_fields):
    strip = StripWithChildDevices(hass, integration, **device_fields)
    assert describe_plug(hass, strip.add("switch", OUTLET, outlet=OUTLET))["protocol"] == "Zigbee"


async def test_an_outlet_on_a_child_device_keeps_its_own_device_page(hass: HomeAssistant):
    strip = StripWithChildDevices(hass)
    plug = strip.add("switch", OUTLET, outlet=OUTLET)
    assert describe_plug(hass, plug)["device_id"] == strip.outlet_device(OUTLET).id


async def test_an_outlet_on_a_child_device_measures_power_if_it_or_its_strip_does(hass: HomeAssistant):
    strip = StripWithChildDevices(hass)
    measured = strip.add("switch", "strip_1", outlet="1")
    strip.add("sensor", "strip_1_power", outlet="1", measures="power")
    unmeasured = strip.add("switch", "strip_2", outlet="2")
    assert describe_plug(hass, measured)["measures_power"] is True
    assert describe_plug(hass, unmeasured)["measures_power"] is False
    strip.add("sensor", "strip_power", measures="power")
    assert describe_plug(hass, unmeasured)["measures_power"] is True
