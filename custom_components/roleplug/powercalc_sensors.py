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
    Powercalc can change what it saves at any time. Anything unexpected counts as not saved: then a sensor
    isn't suggested, or power counted twice isn't noticed, but everything else keeps working.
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
NO_ENTITY = "sensor.dummy"
"""Saved instead of a plug when the estimate isn't for any entity."""
MEASURED_BY = "appliance_power_sensor"
"""The plug's own power sensor, which Total power includes."""
ENTERED_BY_SOMEONE = ("fixed", "linear", "playbook")
"""How much the appliance uses. Not "multi_switch": that's what a power strip itself uses."""
TOTAL = "_total"
"""How the ids of Total power and Total energy go on, after the id of the saved setup."""
ID_SEPARATOR = "_"
APPLIANCE, PLUG_ITSELF = "appliance", "plug itself"
"""Whose power is in a sensor."""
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

    @property
    def plug(self) -> str | None:
        plug = self.saved_text(ESTIMATED_PLUG)
        return None if plug == NO_ENTITY else plug

    @property
    def measured_by(self) -> str | None:
        return self.saved_text(MEASURED_BY)

    @property
    def is_an_estimate(self) -> bool:
        """Of what the appliance uses, entered by someone."""
        return not self.is_a_total and any(self.setup.get(how) for how in ENTERED_BY_SOMEONE)

    def saved_text(self, name: str) -> str | None:
        saved = self.setup.get(name)
        return saved if isinstance(saved, str) and saved else None


def estimate_for_plug(plug: str, power_sensors: list[PowercalcSensor]) -> list[str]:
    """What the appliance on this plug uses. Empty if none says so, or several do."""
    found = [each.entity_id for each in power_sensors if each.is_an_estimate and each.plug == plug]
    return found if len(found) == ONE else []


def totals_including(measured: list[str], power_sensors: list[PowercalcSensor]) -> list[str]:
    """Those that have one of these measurements in them."""
    return [each.entity_id for each in power_sensors if each.is_a_total and each.measured_by in measured]


def counted_by_energy_sensor(energy: PowercalcSensor, power_sensors: list[PowercalcSensor]) -> list[str]:
    """The power sensors with the same electricity in them. Empty if nothing says which those are."""
    same_setup = [each for each in power_sensors if each.setup_id == energy.setup_id]
    if energy.is_a_total:
        return [*(each.entity_id for each in same_setup), *([energy.measured_by] if energy.measured_by else [])]
    # Total power has Device power in it, so Device energy is in there too.
    return [
        each.entity_id
        for each in same_setup
        if each.is_a_total or energy.own_id.startswith(each.own_id + ID_SEPARATOR)
    ]


def added_up_twice(chosen: list[str], power_sensors: list[PowercalcSensor], measured_at: dict[str, list[str]]) -> list[str]:
    """Which of the chosen sensors, added together, have the same power in them. In the order chosen.
    Device power beside the plug's own measurement is fine: that's another watt or so, really used.
    power_sensors: Powercalc's among the chosen. measured_at: {plug: its own power sensors}."""
    in_it: dict[str, set[tuple[str, str | None]]] = {each: set() for each in chosen}
    for each in power_sensors:
        if each.is_an_estimate or each.is_a_total:
            appliance = (APPLIANCE, each.plug or each.setup_id)
            in_it[each.entity_id].add(appliance)
            measured = [*measured_at.get(each.plug or "", []), each.measured_by]
            for sensor in in_it.keys() & set(measured):
                in_it[sensor].add(appliance)
        if not each.is_an_estimate:
            in_it[each.entity_id].add((PLUG_ITSELF, each.setup_id or each.own_id))
    return [
        each for each in in_it
        if any(in_it[each] & power for other, power in in_it.items() if other != each)
    ]
