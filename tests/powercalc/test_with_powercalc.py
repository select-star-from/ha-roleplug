"""RolePlug beside the real Powercalc, to hear of changes in it that matter to RolePlug.

Every sensor is set up through Powercalc's own forms, so what it saves is what it really saves.
Then RolePlug has to find the right ones. The details are in test_powercalc_sensors.py and
test_plug_power_sensors.py, which don't need Powercalc.
"""

import json
import os

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import device_registry, entity_registry
from homeassistant.setup import async_setup_component

from custom_components.roleplug.plug_power_sensors import (
    chosen_sensors_added_up_twice,
    device_measures_power,
    power_sensors_beside_energy_sensor,
    power_sensors_of_plugs,
)

from ..plug_devices import ENERGY, POWER, register_plug_with_sensors
from ..roleplug_setup import create_switch

POWERCALC = "powercalc"
WITHOUT_TOTALS = "v1.28.0"
"""The last release of Powercalc that has no Total power. Remove this once a newer one is out."""
MAKER, MODEL = "pretend_maker", "pretend_plug"
PROFILE = {
    "name": "Pretend plug",
    "device_type": "smart_switch",
    "device_specs": {"form_factor": "plug", "power_monitoring": True},
    "calculation_strategy": "fixed",
    "only_self_usage": True,
    "standby_power": 0.4,
    "standby_power_on": 1.1,
}
"""What Powercalc's library knows about a plug: only what the plug itself uses."""
MOST_STEPS = 12
HEATER_WATTS = 1500


@pytest.fixture(autouse=True)
async def powercalc_with_one_plug_in_its_library(hass: HomeAssistant, tmp_path):
    profile = tmp_path / "powercalc" / "profiles" / MAKER / MODEL
    profile.mkdir(parents=True)
    (profile / "model.json").write_text(json.dumps(PROFILE))
    hass.config.config_dir = str(tmp_path)
    settings = {"disable_library_download": True, "discovery": {"enabled": False}}
    assert await async_setup_component(hass, POWERCALC, {POWERCALC: settings})
    await hass.async_block_till_done()


async def fill_in_powercalcs_forms(hass: HomeAssistant, kind: str, answers: dict) -> None:
    """Goes through them like a person does. answers: {field: answer}, for whichever form asks it."""
    flows = hass.config_entries.flow
    step = await flows.async_init(POWERCALC, context={"source": "user"})
    step = await flows.async_configure(step["flow_id"], {"next_step_id": kind})
    for _ in range(MOST_STEPS):
        if step["type"] is FlowResultType.CREATE_ENTRY:
            await hass.async_block_till_done()
            return
        assert step["type"] is FlowResultType.FORM and not step["errors"], f"Powercalc's forms have changed: {step}"
        step = await flows.async_configure(step["flow_id"], answers_for(step["data_schema"].schema, answers))
    pytest.fail(f"Powercalc's forms have changed: still not done at {step['step_id']}")


def answers_for(fields: dict, answers: dict) -> dict:
    return {str(field): answers[str(field)] for field in fields if str(field) in answers}


def powercalc_sensors(hass: HomeAssistant, plug: str, measures: str) -> list[str]:
    entities = entity_registry.async_get(hass)
    on_the_device = entity_registry.async_entries_for_device(entities, entities.async_get(plug).device_id)
    return [each.entity_id for each in on_the_device if each.platform == POWERCALC and each.original_device_class == measures]


def plug_that_measures(hass: HomeAssistant) -> tuple[str, str, str]:
    """(plug, power sensor, energy sensor). It's on, and measures 100 W."""
    plug, power, energy = register_plug_with_sensors(hass, "plug")
    device = entity_registry.async_get(hass).async_get(plug).device_id
    device_registry.async_get(hass).async_update_device(device, manufacturer=MAKER, model=MODEL)
    hass.states.async_set(plug, "on")
    hass.states.async_set(power, "100", {"device_class": POWER, "unit_of_measurement": "W", "state_class": "measurement"})
    hass.states.async_set(energy, "5", {"device_class": ENERGY, "unit_of_measurement": "kWh", "state_class": "total_increasing"})
    return plug, power, energy


async def estimate(hass: HomeAssistant, plug: str, watts: int) -> None:
    await fill_in_powercalcs_forms(hass, "virtual_power", {
        "entity_id": plug, "mode": "fixed", "fixed_value": {"active_choice": "power", "power": watts},
    })


async def test_device_power_beside_a_plug_that_measures(hass: HomeAssistant):
    plug, own, own_energy = plug_that_measures(hass)
    await fill_in_powercalcs_forms(hass, "menu_library", {"entity_id": plug, "confirm_autodisovered_model": True})
    [device_power], [device_energy] = powercalc_sensors(hass, plug, POWER), powercalc_sensors(hass, plug, ENERGY)
    assert float(hass.states.get(device_power).state) == PROFILE["standby_power_on"]
    assert power_sensors_of_plugs(hass, [plug]) == [own]
    assert power_sensors_beside_energy_sensor(hass, own_energy) == [own]
    assert power_sensors_beside_energy_sensor(hass, device_energy) == [device_power]
    assert chosen_sensors_added_up_twice(hass, [own, device_power]) == []


async def test_device_power_is_not_suggested_for_a_plug_that_does_not_measure(hass: HomeAssistant):
    plug, own, own_energy = plug_that_measures(hass)
    for sensor in (own, own_energy):
        entity_registry.async_get(hass).async_remove(sensor)
    await fill_in_powercalcs_forms(hass, "menu_library", {"entity_id": plug, "confirm_autodisovered_model": True})
    assert len(powercalc_sensors(hass, plug, POWER)) == 1
    assert power_sensors_of_plugs(hass, [plug]) == []
    assert not device_measures_power(hass, plug)


@pytest.mark.skipif(os.environ.get("POWERCALC_VERSION") == WITHOUT_TOTALS, reason="This Powercalc has no Total power")
async def test_total_power_has_the_plugs_own_measurement_in_it(hass: HomeAssistant):
    plug, own, own_energy = plug_that_measures(hass)
    await fill_in_powercalcs_forms(hass, "menu_library", {
        "entity_id": plug, "confirm_autodisovered_model": True, "include_appliance_power": True,
        "appliance_power_sensor": own,
    })
    power = sorted(powercalc_sensors(hass, plug, POWER), key=lambda each: float(hass.states.get(each).state))
    assert len(power) == 2, f"Expected Device power and Total power, but found {power}"
    device_power, total_power = power
    assert power_sensors_of_plugs(hass, [plug]) == [own]
    assert chosen_sensors_added_up_twice(hass, [own, device_power, total_power]) == [own, device_power, total_power]
    assert set(power_sensors_beside_energy_sensor(hass, own_energy)) == {own, total_power}
    counted = [set(power_sensors_beside_energy_sensor(hass, each)) for each in powercalc_sensors(hass, plug, ENERGY)]
    assert sorted(counted, key=len) == [{device_power, total_power}, {own, device_power, total_power}]


async def test_an_estimate_stands_in_for_a_plug_that_does_not_measure(hass: HomeAssistant):
    plug, own, own_energy = plug_that_measures(hass)
    await estimate(hass, plug, HEATER_WATTS)
    [estimated], [estimated_energy] = powercalc_sensors(hass, plug, POWER), powercalc_sensors(hass, plug, ENERGY)
    assert float(hass.states.get(estimated).state) == HEATER_WATTS
    assert power_sensors_of_plugs(hass, [plug]) == [own]
    assert chosen_sensors_added_up_twice(hass, [own, estimated]) == [own, estimated]
    assert power_sensors_beside_energy_sensor(hass, estimated_energy) == [estimated]
    for sensor in (own, own_energy):
        entity_registry.async_get(hass).async_remove(sensor)
    assert power_sensors_of_plugs(hass, [plug]) == [estimated]


async def test_an_estimate_for_a_virtual_switch_goes_by_whether_it_is_in_service(hass: HomeAssistant):
    """As the README says under "Plugs that don't measure power"."""
    hass.states.async_set("switch.plug", "on")
    await create_switch(hass, "Heater", ["switch.plug"])
    await estimate(hass, "switch.heater", HEATER_WATTS)
    [estimated] = powercalc_sensors(hass, "switch.heater", POWER)
    assert float(hass.states.get(estimated).state) == HEATER_WATTS
    await hass.services.async_call("switch", "turn_off", {"entity_id": "switch.heater_in_service"}, blocking=True)
    await hass.async_block_till_done()
    assert hass.states.get(estimated).state == "unavailable"
