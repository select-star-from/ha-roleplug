"""Sensor entities: "Power" and "Energy", when power monitoring is on.

WHAT THIS DOES
    Power: the chosen power sensor's reading, shown on this device so it stays
    put when the plug or sensor behind it is swapped.
    Energy: kilowatt-hours added up in power_monitoring.py. It saves its total and
    carries on from it after a restart or a plug swap, so the Energy dashboard
    sees one unbroken history.
"""

from homeassistant.components.sensor import (
    RestoreSensor,
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.const import UnitOfEnergy, UnitOfPower
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import RolePlugEntry
from .device_contents import ENERGY, POWER, entities_this_switch_needs
from .entity import VirtualSwitchEntity, add_entities_for_each_switch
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
    """Power and Energy, if power monitoring is on."""
    needed = entities_this_switch_needs(virtual_switch.settings)
    entities = []
    if POWER in needed:
        entities.append(PowerSensor(virtual_switch))
    if ENERGY in needed:
        entities.append(EnergySensor(virtual_switch))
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
        if last_data is not None and last_data.native_value is not None:
            self.virtual_switch.energy.restore(float(last_data.native_value))
            self.async_write_ha_state()

    @property
    def native_value(self) -> float:
        return round(self.virtual_switch.energy.kilowatt_hours, ENERGY_DECIMAL_PLACES)
