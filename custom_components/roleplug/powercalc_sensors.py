"""Which of Powercalc's sensors say what a plug's appliance uses, and what each counts.  (pure: no Home Assistant imports)

WHAT THIS DOES
    Powercalc, a separate integration, estimates power. It can add up to three power sensors to a plug's device:
        the appliance's  worked out from what someone entered, such as 50 W while it's on
        Device power     what the plug itself uses, about 1 W
        Total power      Device power and the plug's own measurement together
    Names don't tell them apart, as they can be changed. What Powercalc saved does: something entered about the
    appliance's use, and which plug that's for. An estimate that comes only from Powercalc's library, such as
    a smart bulb's, is saved the same way as Device power, so it's never taken for the appliance's.
    Nor is a sensor set up in YAML, as nothing is saved for it.
    Each energy sensor adds up one of those power sensors, and its id starts with that one's.
READS
    Powercalc's sensors on a plug's device: their ids, and what Powercalc saved for each.
WRITES
    Nothing. Returns an answer.
"""

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

POWERCALC = "powercalc"
"""The integration's name inside Home Assistant."""

# What Powercalc calls things in its saved setup.
ESTIMATED_PLUG = "entity_id"
MEASURED_BY = "appliance_power_sensor"
"""The plug's own power sensor, which Total power includes."""
ENTERED_BY_SOMEONE = ("fixed", "linear", "playbook")
"""How much the appliance uses. Not "multi_switch": that's what a power strip itself uses."""
TOTAL = "_total"
"""How the ids of Total power and Total energy go on, after the id of the saved setup."""
ID_SEPARATOR = "_"
ONE = 1


@dataclass(frozen=True)
class PowercalcSensor:
    entity_id: str
    own_id: str
    """Powercalc's own id for it, which survives renaming."""
    setup_id: str | None = None
    """None if it was set up in YAML."""
    setup: Mapping[str, Any] = field(default_factory=dict)

    @property
    def is_a_total(self) -> bool:
        """Total power, Total energy, or something Powercalc made from that, such as today's."""
        total = f"{self.setup_id}{TOTAL}"
        return self.setup_id is not None and (self.own_id == total or self.own_id.startswith(total + ID_SEPARATOR))


def estimate_for_plug(plug: str, power_sensors: list[PowercalcSensor]) -> list[str]:
    """What the appliance on this plug uses. Empty if none says so, or several do."""
    found = [
        each.entity_id
        for each in power_sensors
        if not each.is_a_total
        and each.setup.get(ESTIMATED_PLUG) == plug
        and any(each.setup.get(how) for how in ENTERED_BY_SOMEONE)
    ]
    return found if len(found) == ONE else []


def totals_including(measured: list[str], power_sensors: list[PowercalcSensor]) -> list[str]:
    """Those that have one of these measurements in them."""
    return [each.entity_id for each in power_sensors if each.is_a_total and each.setup.get(MEASURED_BY) in measured]


def counted_by_energy_sensor(energy: PowercalcSensor, power_sensors: list[PowercalcSensor]) -> list[str]:
    """The power sensors with the same electricity in them. Empty if nothing says which those are."""
    same_setup = [each for each in power_sensors if each.setup_id == energy.setup_id]
    if energy.is_a_total:
        measured = energy.setup.get(MEASURED_BY)
        return [*(each.entity_id for each in same_setup), *([measured] if measured else [])]
    # Total power has Device power in it, so Device energy is in there too.
    return [
        each.entity_id
        for each in same_setup
        if each.is_a_total or energy.own_id.startswith(each.own_id + ID_SEPARATOR)
    ]
