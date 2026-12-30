"""The "Download diagnostics" buttons: on a virtual switch's device page, and on RolePlug's page.

WHAT THIS DOES
    Saves each switch's settings and what it sees right now (each plug's state,
    power, running, in service, schedule) to a file, for working out what went wrong.
"""

from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntry

from . import RolePlugEntry
from .settings_keys import DOMAIN
from .virtual_switch import VirtualSwitch


def describe(virtual_switch: VirtualSwitch) -> dict[str, Any]:
    return {
        "settings": virtual_switch.settings,
        "switch_state": virtual_switch.state.value,
        "plug_states": virtual_switch.plug_states,
        "can_dim": virtual_switch.can_dim,
        "brightness": virtual_switch.brightness,
        "in_service": virtual_switch.in_service,
        "automatic_schedule_on": virtual_switch.automatic_schedule_on,
        "watts": virtual_switch.watts,
        "running": virtual_switch.running,
        "energy_kilowatt_hours": virtual_switch.energy.kilowatt_hours,
        "season_kilowatt_hours": virtual_switch.season_energy.kilowatt_hours,
    }


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: RolePlugEntry
) -> dict[str, Any]:
    """Every virtual switch, by name."""
    return {
        virtual_switch.name: describe(virtual_switch)
        for virtual_switch in entry.runtime_data.values()
    }


async def async_get_device_diagnostics(
    hass: HomeAssistant, entry: RolePlugEntry, device: DeviceEntry
) -> dict[str, Any]:
    """The one virtual switch this device belongs to."""
    for domain, switch_id in device.identifiers:
        if domain == DOMAIN and switch_id in entry.runtime_data:
            return describe(entry.runtime_data[switch_id])
    return {}
