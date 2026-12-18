"""The "Download diagnostics" button on a virtual switch's device page.

WHAT THIS DOES
    Saves the switch's settings and what it sees right now (each plug's state,
    power, running, season, schedule) to a file, for working out what went wrong.
"""

from typing import Any

from homeassistant.core import HomeAssistant

from . import VirtualSwitchEntry


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: VirtualSwitchEntry
) -> dict[str, Any]:
    virtual_switch = entry.runtime_data
    return {
        "settings": virtual_switch.settings,
        "switch_state": virtual_switch.state.value,
        "plug_states": virtual_switch.plug_states,
        "in_use_this_season": virtual_switch.in_use_this_season,
        "automatic_schedule_on": virtual_switch.automatic_schedule_on,
        "watts": virtual_switch.watts,
        "running": virtual_switch.running,
        "energy_kilowatt_hours": virtual_switch.energy.kilowatt_hours,
    }
