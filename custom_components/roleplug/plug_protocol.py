"""How a plug is connected: Z-Wave, Zigbee, Wi-Fi and so on.  (pure: no Home Assistant imports)

WHAT THIS DOES
    Home Assistant doesn't record this in one place, so it's worked out from three signs:
        a Zigbee address on the device      it's Zigbee, whichever hub it came through
        Zigbee2MQTT's name in its IDs       it arrives through MQTT, but it's Zigbee
        the integration it belongs to       when that leaves only one answer
    Otherwise there's no answer: better none than a wrong one.
READS
    What's passed in.
WRITES
    Nothing.
"""

from collections.abc import Iterable

ZWAVE = "Z-Wave"
ZIGBEE = "Zigbee"
WIFI = "Wi-Fi"
MATTER = "Matter"
"""Over Wi-Fi or Thread: Home Assistant doesn't say which."""
MQTT = "MQTT"
"""Not a radio, but all that's known about a plug that reports through MQTT."""

ZIGBEE_ADDRESS = "zigbee"
"""The kind of address Home Assistant files a Zigbee device under."""
ZIGBEE2MQTT_ID = "zigbee2mqtt_"
"""How the IDs of Zigbee2MQTT's devices start, such as "zigbee2mqtt_0x00158d0001a2b3c4"."""

PROTOCOL_OF_INTEGRATION = {
    "zwave_js": ZWAVE,
    "zha": ZIGBEE,
    "deconz": ZIGBEE,
    "matter": MATTER,
    "mqtt": MQTT,
    "tasmota": WIFI,
    "tplink": WIFI,
    "wemo": WIFI,
}
"""Only integrations whose plugs all connect the same way. ESPHome isn't here: it can also be Thread or Ethernet."""


def protocol_of(integration: str, address_kinds: Iterable[str], device_ids: Iterable[str]) -> str | None:
    """None when it can't be told."""
    if ZIGBEE_ADDRESS in address_kinds or any(device_id.startswith(ZIGBEE2MQTT_ID) for device_id in device_ids):
        return ZIGBEE
    return PROTOCOL_OF_INTEGRATION.get(integration)
