"""Test helper: a plug that sits on a device with its own power and energy sensors,
the way most smart plugs show up in Home Assistant. And a power strip whose outlets are
child devices: parts of the strip, each with a device page of its own.

Only the registries are filled in (device and entities); that's all RolePlug reads
to find a plug's power sensor.
"""

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry, entity_registry
from pytest_homeassistant.common import MockConfigEntry

PLUG_MAKER = "some_plug_brand"
"""Stands in for the integration that made the plug."""
POWER = "power"
ENERGY = "energy"


def register_plug_with_sensors(hass: HomeAssistant, plug_name: str) -> tuple[str, str, str]:
    """switch.<plug_name>, sensor.<plug_name>_power and sensor.<plug_name>_energy, all on one device.
    Returns their entity ids: (plug, power sensor, energy sensor)."""
    maker = MockConfigEntry(domain=PLUG_MAKER)
    maker.add_to_hass(hass)
    device = device_registry.async_get(hass).async_get_or_create(
        config_entry_id=maker.entry_id, identifiers={(PLUG_MAKER, plug_name)}, name=plug_name
    )
    entities = entity_registry.async_get(hass)

    def register(domain: str, suffix: str, device_class: str | None) -> str:
        return entities.async_get_or_create(
            domain,
            PLUG_MAKER,
            f"{plug_name}{suffix}",
            device_id=device.id,
            suggested_object_id=f"{plug_name}{suffix}",
            original_device_class=device_class,
            config_entry=maker,
        ).entity_id

    return (
        register("switch", "", None),
        register("sensor", f"_{POWER}", POWER),
        register("sensor", f"_{ENERGY}", ENERGY),
    )


class StripWithChildDevices:
    """A power strip: one device, with a child device for each outlet that's added.
    Entities go on an outlet's child device, or on the strip itself if no outlet is named."""

    def __init__(self, hass: HomeAssistant, integration: str = PLUG_MAKER, **device_fields) -> None:
        self.hass = hass
        self.integration = integration
        self.entry: ConfigEntry = MockConfigEntry(domain=integration)
        self.entry.add_to_hass(hass)
        self.strip = device_registry.async_get(hass).async_get_or_create(
            config_entry_id=self.entry.entry_id, **{"identifiers": {(integration, "strip")}, **device_fields}
        )

    def outlet_device(self, outlet: str) -> device_registry.ChildDeviceEntry:
        return device_registry.async_get(self.hass).async_get_or_create_child(
            config_entry_id=self.entry.entry_id,
            identifiers={(self.integration, f"part-{outlet}")},
            name=outlet,
            parent_device_id=self.strip.id,
        )

    def add(self, domain: str, own_id: str, outlet: str | None = None, measures: str | None = None, **fields) -> str:
        """Returns the entity id: <domain>.<own_id>."""
        return entity_registry.async_get(self.hass).async_get_or_create(
            domain,
            self.integration,
            own_id,
            device_id=self.outlet_device(outlet).id if outlet else self.strip.id,
            suggested_object_id=own_id,
            original_device_class=measures,
            config_entry=self.entry,
            **fields,
        ).entity_id


class PowercalcOn:
    """Powercalc, set up for one plug. Its sensors go on the plug's own device, with the ids Powercalc gives them.
    entered: what it saved about the appliance, such as fixed={"power": 50}. None of that: only the plug's own use."""

    def __init__(self, hass: HomeAssistant, plug: str, **entered) -> None:
        self.hass = hass
        self.plug = plug
        self.entry = MockConfigEntry(domain="powercalc", data={"sensor_type": "virtual_power", "entity_id": plug, **entered})
        self.entry.add_to_hass(hass)

    def add(self, name: str, own_id: str, measures: str = POWER, **fields) -> str:
        """Returns the entity id: sensor.<name>."""
        entities = entity_registry.async_get(self.hass)
        return entities.async_get_or_create(
            "sensor",
            "powercalc",
            own_id,
            device_id=entities.async_get(self.plug).device_id,
            suggested_object_id=name,
            original_device_class=measures,
            **{"config_entry": self.entry, **fields},
        ).entity_id

    def add_estimate(self, name: str) -> tuple[str, str]:
        """(power, energy): Device power and Device energy, or the appliance's if that was entered."""
        return self.add(name, f"pc_{self.plug}"), self.add(f"{name}_kwh", f"pc_{self.plug}_energy", ENERGY)

    def add_totals(self, name: str) -> tuple[str, str]:
        """(Total power, Total energy)"""
        own_id = f"{self.entry.entry_id}_total"
        return self.add(name, own_id), self.add(f"{name}_kwh", f"{own_id}_energy", ENERGY)
