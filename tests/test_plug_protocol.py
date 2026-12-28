"""Tests for plug_protocol.py: how a plug is connected, worked out from what Home Assistant knows."""

import pytest

from custom_components.roleplug.plug_protocol import (
    MATTER,
    MQTT,
    WIFI,
    ZIGBEE,
    ZWAVE,
    protocol_of,
)

NO_ADDRESS: set[str] = set()
MAC_ADDRESS = {"mac"}
ZIGBEE_ADDRESS = {"zigbee"}
ORDINARY_ID = {"1234"}


@pytest.mark.parametrize(
    ("integration", "protocol"),
    [("zwave_js", ZWAVE), ("zha", ZIGBEE), ("matter", MATTER), ("mqtt", MQTT), ("tplink", WIFI)],
)
def test_the_integration_tells_the_protocol(integration: str, protocol: str):
    assert protocol_of(integration, NO_ADDRESS, ORDINARY_ID) == protocol


def test_a_zigbee2mqtt_plug_is_zigbee_although_it_arrives_through_mqtt():
    assert protocol_of("mqtt", NO_ADDRESS, {"zigbee2mqtt_0x00158d0001a2b3c4"}) == ZIGBEE


def test_a_zigbee_address_tells_it_whichever_hub_the_plug_is_on():
    assert protocol_of("some_hub", ZIGBEE_ADDRESS, ORDINARY_ID) == ZIGBEE


def test_an_unknown_integration_gives_no_answer_rather_than_a_guess():
    """A network address doesn't settle it: it could be Wi-Fi or a cable, or belong to a hub."""
    assert protocol_of("some_plug_brand", MAC_ADDRESS, ORDINARY_ID) is None
