"""What the RolePlug page in the sidebar can ask Home Assistant for.

WHAT THIS DOES
    "roleplug/switches": every virtual switch, with what the page shows about it
    (name, entity ids, switch or light, area, plugs, icon, device). The page reads
    live on/off state itself, straight from Home Assistant, so it never goes stale.
    Admins only, like the page itself.
READS
    The saved switches, the entity, device and area registries.
WRITES
    Nothing.
"""

from typing import Any

from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import area_registry, device_registry, entity_registry

from .device_contents import IN_SERVICE, THE_SWITCH, platform_of_the_switch, unique_id_for
from .other_virtual_switches import name_of, roleplug_entries, saved_switches
from .settings_keys import (
    AREA,
    DEFAULT_SETTINGS,
    DOMAIN,
    ICON,
    PLUGS,
    POWER_MONITORING,
    SHOW_AS,
    SHOW_AS_SWITCH,
)

LIST_SWITCHES = f"{DOMAIN}/switches"


def register_panel_api(hass: HomeAssistant) -> None:
    """Make the page's commands available. Done once, when the integration loads."""
    websocket_api.async_register_command(hass, list_switches)


@websocket_api.websocket_command({"type": LIST_SWITCHES})
@websocket_api.require_admin
@callback
def list_switches(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, message: dict[str, Any]
) -> None:
    connection.send_result(message["id"], {"switches": describe_every_switch(hass)})


def describe_every_switch(hass: HomeAssistant) -> list[dict[str, Any]]:
    roleplug_entry_ids = [entry.entry_id for entry in roleplug_entries(hass)]
    entities = entity_registry.async_get(hass)
    devices = device_registry.async_get(hass)
    areas = area_registry.async_get(hass)

    def entity_id_of(switch_id: str, entity_key: str, platform: str) -> str | None:
        """Looked up, not worked out from the name: the entity id may have been changed by hand."""
        return entities.async_get_entity_id(platform, DOMAIN, unique_id_for(switch_id, entity_key))

    def device_of(switch_id: str):
        for entry_id in roleplug_entry_ids:
            device = devices.async_get_device_by_identifier((DOMAIN, switch_id), entry_id)
            if device:
                return device
        return None

    described = []
    for saved in saved_switches(hass):
        settings = {**DEFAULT_SETTINGS, **saved.data}
        device = device_of(saved.subentry_id)
        area_id = device.area_id if device else settings.get(AREA)
        area = areas.async_get_area(area_id) if area_id else None
        described.append(
            {
                "id": saved.subentry_id,
                "name": name_of(saved),
                "entity_id": entity_id_of(
                    saved.subentry_id, THE_SWITCH, platform_of_the_switch(settings)
                ),
                "in_service_entity_id": entity_id_of(saved.subentry_id, IN_SERVICE, SHOW_AS_SWITCH),
                "show_as": settings.get(SHOW_AS, SHOW_AS_SWITCH),
                "plugs": list(settings.get(PLUGS, [])),
                "area": area.name if area else None,
                "icon": settings.get(ICON),
                "device_id": device.id if device else None,
                "power_monitoring": bool(settings[POWER_MONITORING]),
            }
        )
    return described
