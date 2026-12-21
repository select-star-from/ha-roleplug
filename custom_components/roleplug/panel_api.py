"""What the RolePlug page in the sidebar can ask Home Assistant for.

WHAT THIS DOES
    "roleplug/switches": every virtual switch, with what the page shows about it
        (name, entity ids, switch or light, area, plugs, icon, device). The page reads
        live on/off state itself, straight from Home Assistant, so it never goes stale.
    "roleplug/add_choices": what the guided Add can offer: plugs, areas, names taken.
    "roleplug/plug_power_sensors": the power sensors that belong to the chosen plugs.
    "roleplug/add_switch": save a new virtual switch, after the same checks the forms use.
    Admins only, like the page itself.
READS
    The saved switches, the entity, device and area registries, the plugs' states.
WRITES
    A new virtual switch (a sub-entry of RolePlug); __init__.py then starts it.
"""

from types import MappingProxyType
from typing import Any

import voluptuous as vol
from homeassistant.components import websocket_api
from homeassistant.config_entries import ConfigSubentry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import area_registry, device_registry, entity_registry
from homeassistant.helpers import config_validation as cv

from .device_contents import IN_SERVICE, THE_SWITCH, platform_of_the_switch, unique_id_for
from .other_virtual_switches import (
    entities_made_by_virtual_switches,
    name_of,
    names_of_other_switches,
    roleplug_entries,
    saved_switches,
)
from .plug_power_sensors import power_sensors_of_plugs
from .settings_keys import (
    AREA,
    DEFAULT_SETTINGS,
    DOMAIN,
    HIGHEST_RUNNING_ABOVE_WATTS,
    HIGHEST_RUNNING_FOR_SECONDS,
    ICON,
    LOWEST_RUNNING_ABOVE_WATTS,
    LOWEST_RUNNING_FOR_SECONDS,
    NAME,
    PLUGS,
    POWER_SENSOR,
    RUNNING_ABOVE_WATTS,
    RUNNING_FOR_SECONDS,
    SCHEDULE_SWITCH,
    SHOW_AS,
    SHOW_AS_CHOICES,
    SHOW_AS_SWITCH,
    SHOWS_ON_WHEN,
    SHOWS_ON_WHEN_CHOICES,
    SWITCHABLE_PLUG_DOMAINS,
    TRACK_ENERGY,
    TRACK_RUNNING,
    VIRTUAL_SWITCH,
)
from .setup_checks import check_basics, check_plugs, check_power

LIST_SWITCHES = f"{DOMAIN}/switches"
ADD_CHOICES = f"{DOMAIN}/add_choices"
PLUG_POWER_SENSORS = f"{DOMAIN}/plug_power_sensors"
ADD_SWITCH = f"{DOMAIN}/add_switch"

ADDING_A_NEW_SWITCH = None
"""While adding there is no "this switch" yet, so every saved switch counts as "other"."""
FRIENDLY_NAME = "friendly_name"

NEW_SWITCH_SETTINGS = vol.Schema(
    {
        vol.Required(NAME): cv.string,
        vol.Required(SHOW_AS): vol.In(SHOW_AS_CHOICES),
        vol.Optional(AREA): cv.string,
        vol.Optional(ICON): cv.icon,
        vol.Required(PLUGS): [cv.entity_id],
        vol.Required(SHOWS_ON_WHEN): vol.In(SHOWS_ON_WHEN_CHOICES),
        vol.Optional(POWER_SENSOR): cv.entity_id,
        vol.Required(TRACK_RUNNING): cv.boolean,
        vol.Required(TRACK_ENERGY): cv.boolean,
        vol.Optional(RUNNING_ABOVE_WATTS): vol.All(
            vol.Coerce(float), vol.Range(LOWEST_RUNNING_ABOVE_WATTS, HIGHEST_RUNNING_ABOVE_WATTS)
        ),
        vol.Optional(RUNNING_FOR_SECONDS): vol.All(
            vol.Coerce(float), vol.Range(LOWEST_RUNNING_FOR_SECONDS, HIGHEST_RUNNING_FOR_SECONDS)
        ),
        vol.Required(SCHEDULE_SWITCH): cv.boolean,
    }
)
"""Everything the guided Add sends: the same settings the Add form saves."""


def register_panel_api(hass: HomeAssistant) -> None:
    """Make the page's commands available. Done once, when the integration loads."""
    for command in (list_switches, add_choices, plug_power_sensors, add_switch):
        websocket_api.async_register_command(hass, command)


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
                "track_running": bool(settings[TRACK_RUNNING]),
                "track_energy": bool(settings[TRACK_ENERGY]),
            }
        )
    return described


# ── The guided Add ────────────────────────────────────────────────────────
@websocket_api.websocket_command({"type": ADD_CHOICES})
@websocket_api.require_admin
@callback
def add_choices(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, message: dict[str, Any]
) -> None:
    connection.send_result(
        message["id"],
        {
            "plugs": plugs_on_offer(hass),
            "areas": [
                {"area_id": area.id, "name": area.name}
                for area in area_registry.async_get(hass).async_list_areas()
            ],
            "names_taken": names_of_other_switches(hass, ADDING_A_NEW_SWITCH),
        },
    )


def plugs_on_offer(hass: HomeAssistant) -> list[dict[str, str]]:
    """Everything that switches on and off, except RolePlug's own switches. Sorted by name."""
    made_by_roleplug = set(entities_made_by_virtual_switches(hass))
    offered = [
        {"entity_id": state.entity_id, "name": state.attributes.get(FRIENDLY_NAME, state.entity_id)}
        for state in hass.states.async_all(SWITCHABLE_PLUG_DOMAINS)
        if state.entity_id not in made_by_roleplug
    ]
    return sorted(offered, key=lambda plug: plug["name"].casefold())


@websocket_api.websocket_command(
    {vol.Required("type"): PLUG_POWER_SENSORS, vol.Required(PLUGS): [cv.entity_id]}
)
@websocket_api.require_admin
@callback
def plug_power_sensors(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, message: dict[str, Any]
) -> None:
    connection.send_result(message["id"], {"sensors": power_sensors_of_plugs(hass, message[PLUGS])})


@websocket_api.websocket_command(
    {vol.Required("type"): ADD_SWITCH, vol.Required("settings"): NEW_SWITCH_SETTINGS}
)
@websocket_api.require_admin
@callback
def add_switch(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, message: dict[str, Any]
) -> None:
    """Check the answers like the Add form does. Problems go back by field, to show beside it."""
    settings = {**DEFAULT_SETTINGS, **message["settings"]}
    settings[NAME] = settings[NAME].strip()
    problems = {
        **check_basics(settings[NAME], names_of_other_switches(hass, ADDING_A_NEW_SWITCH)),
        **check_plugs(settings[PLUGS]),
        **check_power(settings[TRACK_RUNNING], settings[TRACK_ENERGY], settings.get(POWER_SENSOR)),
    }
    if problems:
        connection.send_result(message["id"], {"problems": problems})
        return
    new_switch = ConfigSubentry(
        data=MappingProxyType(settings),
        subentry_type=VIRTUAL_SWITCH,
        title=settings[NAME],
        unique_id=None,
    )
    (roleplug,) = roleplug_entries(hass)
    hass.config_entries.async_add_subentry(roleplug, new_switch)
    connection.send_result(message["id"], {"switch_id": new_switch.subentry_id})
