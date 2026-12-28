"""Tests for plug_details.py: maker, model, protocol and power monitoring of a plug."""

from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry, entity_registry
from homeassistant.loader import async_get_integration
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.roleplug.plug_details import describe_plug

from .plug_devices import register_plug_with_sensors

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
