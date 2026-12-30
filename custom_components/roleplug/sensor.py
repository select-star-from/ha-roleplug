"""Sensor entities: "Power", "Energy" and "Energy this season", when power monitoring is on.

WHAT THIS DOES
    Power: the chosen power sensor's reading, shown on this device so it stays
    put when the plug or sensor behind it is swapped.
    Energy: kilowatt-hours added up in power_monitoring.py. It saves its total and
    carries on from it after a restart or a plug swap, so the Energy dashboard
    sees one unbroken history.
    Energy this season: the same, but from zero each season (season_energy.py), for a switch with a
    first day. It has no state class on purpose: Home Assistant then doesn't offer it for the Energy
    dashboard, where it would count the same energy again.
"""

from datetime import date
from typing import Any

from homeassistant.components.sensor import (
    RestoreSensor,
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.const import UnitOfEnergy, UnitOfPower
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.restore_state import ExtraStoredData, RestoreEntity

from . import RolePlugEntry
from .device_contents import (
    ENERGY,
    ENERGY_THIS_SEASON,
    POWER,
    entities_this_switch_needs,
)
from .entity import VirtualSwitchEntity, add_entities_for_each_switch
from .season_energy import COUNTED_FROM
from .virtual_switch import VirtualSwitch

PARALLEL_UPDATES = 0
"""No limit: these only read what the virtual switch already knows."""

ENERGY_DECIMAL_PLACES = 3
"""Watt-hour precision: enough for the Energy dashboard, without noisy digits."""


async def async_setup_entry(
    hass: HomeAssistant,
    entry: RolePlugEntry,
    add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    add_entities_for_each_switch(entry, add_entities, sensor_entities_for)


def sensor_entities_for(virtual_switch: VirtualSwitch) -> list[SensorEntity]:
    """Power and the energy counts, if power monitoring is on."""
    needed = entities_this_switch_needs(virtual_switch.settings)
    entities: list[SensorEntity] = []
    if POWER in needed:
        entities.append(PowerSensor(virtual_switch))
    if ENERGY in needed:
        entities.append(EnergySensor(virtual_switch))
    if ENERGY_THIS_SEASON in needed:
        entities.append(SeasonEnergySensor(virtual_switch))
    return entities


class PowerSensor(VirtualSwitchEntity, SensorEntity):
    """Watts now."""

    _attr_device_class = SensorDeviceClass.POWER
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = UnitOfPower.WATT

    def __init__(self, virtual_switch: VirtualSwitch) -> None:
        super().__init__(virtual_switch, POWER)

    @property
    def available(self) -> bool:
        return self.virtual_switch.watts is not None

    @property
    def native_value(self) -> float | None:
        return self.virtual_switch.watts


class EnergySensor(VirtualSwitchEntity, RestoreSensor):
    """Kilowatt-hours since the virtual switch was created."""

    _attr_device_class = SensorDeviceClass.ENERGY
    _attr_state_class = SensorStateClass.TOTAL_INCREASING
    _attr_native_unit_of_measurement = UnitOfEnergy.KILO_WATT_HOUR
    _attr_suggested_display_precision = ENERGY_DECIMAL_PLACES

    def __init__(self, virtual_switch: VirtualSwitch) -> None:
        super().__init__(virtual_switch, ENERGY)

    async def async_added_to_hass(self) -> None:
        """Carry on from the total saved before the restart."""
        await super().async_added_to_hass()
        last_data = await self.async_get_last_sensor_data()
        last_total = last_data.native_value if last_data else None
        if last_total is not None and not isinstance(last_total, date):  # a sensor's value can be a date; a total never is
            self.virtual_switch.energy.restore(float(last_total))
            self.async_write_ha_state()

    @property
    def native_value(self) -> float:
        return round(self.virtual_switch.energy.kilowatt_hours, ENERGY_DECIMAL_PLACES)


class SavedSeason(ExtraStoredData):
    """What Home Assistant keeps for this season's count while it's restarting."""

    def __init__(self, saved: dict[str, Any] | None) -> None:
        self.saved = saved

    def as_dict(self) -> dict[str, Any]:
        return self.saved or {}


class SeasonEnergySensor(VirtualSwitchEntity, SensorEntity, RestoreEntity):
    """Kilowatt-hours since the first day of the season. Unknown until the first season."""

    _attr_device_class = SensorDeviceClass.ENERGY
    _attr_native_unit_of_measurement = UnitOfEnergy.KILO_WATT_HOUR
    _attr_suggested_display_precision = ENERGY_DECIMAL_PLACES

    def __init__(self, virtual_switch: VirtualSwitch) -> None:
        super().__init__(virtual_switch, ENERGY_THIS_SEASON)

    async def async_added_to_hass(self) -> None:
        """Carry on from what was saved before the restart. season_watch.py then checks the day."""
        await super().async_added_to_hass()
        last = await self.async_get_last_extra_data()
        saved = last.as_dict() if last else None
        if saved:
            self.virtual_switch.season_energy.restore(saved)
            self.async_write_ha_state()

    @property
    def extra_restore_state_data(self) -> SavedSeason:
        return SavedSeason(self.virtual_switch.season_energy.to_save())

    @property
    def native_value(self) -> float | None:
        used = self.virtual_switch.season_energy.kilowatt_hours
        return None if used is None else round(used, ENERGY_DECIMAL_PLACES)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        counted_from = self.virtual_switch.season_energy.counted_from
        return {COUNTED_FROM: counted_from.isoformat() if counted_from else None}
