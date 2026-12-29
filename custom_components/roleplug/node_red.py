"""Tell whether Node-RED is set up alongside Home Assistant.

WHAT THIS DOES
    Node-RED keeps its flows to itself, so RolePlug can't list which flows use a
    switch. It can tell whether Node-RED is there, to show the Node-RED version of
    an explanation when it matters. Two signs, either is enough:
        the Node-RED companion integration is installed
        the Node-RED add-on is installed (Home Assistant OS)
    Node-RED running somewhere else without the companion can't be seen.
READS
    The installed integrations, and the add-on list when there is one.
WRITES
    Nothing.
"""

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError

COMPANION_INTEGRATION = "nodered"
ADD_ON_MANAGER = "hassio"
NODE_RED_NAMES = ("nodered", "node-red", "node_red")
"""How the add-on's slug ("a0d7b954_nodered") or name ("Node-RED") spells it."""


def node_red_is_set_up(hass: HomeAssistant) -> bool:
    if hass.config_entries.async_entries(COMPANION_INTEGRATION):
        return True
    return any(looks_like_node_red(name) for name in installed_add_ons(hass))


def installed_add_ons(hass: HomeAssistant) -> list[str]:
    """Slugs and names of the installed add-ons. Empty without Home Assistant OS's add-ons,
    and while their list isn't ready yet (just after a start)."""
    if ADD_ON_MANAGER not in hass.config.components:
        return []
    try:
        from homeassistant.components.hassio import (
            get_addons_list,  # only there with add-ons
        )
    except ImportError:
        return []
    try:
        add_ons = get_addons_list(hass) or []
    except HomeAssistantError:
        return []
    names: list[str] = []
    for add_on in add_ons:
        names += [str(add_on.get("slug", "")), str(add_on.get("name", ""))]
    return names


def looks_like_node_red(slug_or_name: str) -> bool:
    lowered = slug_or_name.lower()
    return any(spelling in lowered for spelling in NODE_RED_NAMES)
