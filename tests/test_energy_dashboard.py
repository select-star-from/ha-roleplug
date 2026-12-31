"""What the Energy dashboard counts twice: the rule (counted_twice.py), then end to end.
In the end-to-end tests Christmas holds Tree and Porch, each on a plug of its own."""

import pytest
from homeassistant.components.energy.data import EnergyManager, async_get_manager
from homeassistant.core import HomeAssistant
from pytest_homeassistant.common import mock_component

from custom_components.roleplug.counted_twice import (
    PLUGS_OWN,
    REMOVE_ONE,
    SET_UPSTREAM,
    Counter,
    find_counted_twice,
)
from custom_components.roleplug.panel_api import ENERGY_COUNTED_TWICE
from custom_components.roleplug.settings_keys import (
    POWER_SENSORS,
    TRACK_ENERGY,
    VIRTUAL_SWITCHES,
)

from .plug_devices import PowercalcOn
from .roleplug_setup import create_switch
from .test_group_energy import CHRISTMAS, TREE, christmas_house
from .test_panel import ask, start_web_server


def switch(name: str, *inside: Counter, sensor: str | None = None) -> Counter:
    counts = {(name, sensor or f"{name}_power")}.union(*(each.counts for each in inside))
    holds = {each.switch_id for each in inside}.union(*(each.holds for each in inside))
    return Counter(name, name, frozenset(counts), frozenset(holds))


def plug_of(name: str) -> Counter:
    return Counter(f"{name}_plug", None, frozenset({(None, f"{name}_power")}))


TREE_, PORCH_, LAMP_ = switch("tree"), switch("porch"), switch("lamp")
OUTDOOR = switch("outdoor", TREE_, PORCH_)
XMAS = switch("christmas", OUTDOOR)
DOWNSTAIRS = switch("downstairs", TREE_, LAMP_)
VALENTINES = switch("valentines", sensor="tree_power")
TREE_PLUG = plug_of("tree")


@pytest.mark.parametrize(("in_dashboard", "upstream_of", "expected"), [
    ([TREE_, PORCH_], {}, []),
    ([XMAS, TREE_], {}, [(SET_UPSTREAM, "tree", "christmas")]),
    ([XMAS, TREE_], {"tree": "christmas"}, []),
    # The nearest one is the one to choose, and then the rest follows.
    ([XMAS, OUTDOOR, TREE_], {"outdoor": "christmas"}, [(SET_UPSTREAM, "tree", "outdoor")]),
    ([XMAS, OUTDOOR, TREE_], {"outdoor": "christmas", "tree": "outdoor"}, []),
    # Two that share a switch, which can have only one Upstream device.
    ([XMAS, DOWNSTAIRS], {}, [(REMOVE_ONE, "christmas", "downstairs")]),
    ([XMAS, DOWNSTAIRS, TREE_], {"tree": "christmas"}, [(REMOVE_ONE, "christmas", "downstairs")]),
    ([XMAS, TREE_], {"tree": "the_whole_house"}, [(REMOVE_ONE, "tree", "christmas")]),
    # A plug's own sensor: said once, about the switch closest to it.
    ([TREE_, TREE_PLUG], {}, [(PLUGS_OWN, "tree", "tree_plug")]),
    ([XMAS, TREE_PLUG], {}, [(PLUGS_OWN, "christmas", "tree_plug")]),
    ([XMAS, TREE_, TREE_PLUG], {"tree": "christmas"}, [(PLUGS_OWN, "tree", "tree_plug")]),
    ([XMAS, TREE_, TREE_PLUG], {"tree": "christmas", "tree_plug": "tree"}, []),
    ([TREE_, TREE_PLUG], {"tree": "tree_plug"}, []),
    ([PORCH_, TREE_PLUG], {}, []),
    # Sharing a plug: only one is in service at a time.
    ([TREE_, VALENTINES], {}, []),
    ([XMAS, VALENTINES], {}, []),
    ([TREE_, VALENTINES, TREE_PLUG], {"tree": "tree_plug"}, [(PLUGS_OWN, "valentines", "tree_plug")]),
    # Upstream devices that go round in a circle.
    ([TREE_, PORCH_], {"tree": "porch", "porch": "tree"}, []),
])
def test_what_is_counted_twice(in_dashboard, upstream_of, expected):
    found = find_counted_twice(in_dashboard, upstream_of)
    assert [(each.way_out, each.first.statistic, each.second.statistic) for each in found] == expected


# ── End to end ────────────────────────────────────────────────────────────
CHRISTMAS_ENERGY, TREE_ENERGY = "sensor.christmas_energy", "sensor.tree_energy"
TREE_PLUG_ENERGY = "sensor.tree_plug_energy"


async def put_in_dashboard(hass: HomeAssistant, *devices: dict) -> None:
    if "energy" not in hass.config.components:
        mock_component(hass, "energy")
    manager = await async_get_manager(hass)
    if "devices" in EnergyManager.default_preferences():  # Home Assistant 2027.1 and newer
        await manager.async_update({"devices": [{"resource": "electricity", **each} for each in devices]})
    else:
        await manager.async_update({"device_consumption": list(devices)})


async def counted_twice(hass: HomeAssistant, hass_ws_client) -> list[tuple]:
    reply = await ask(hass, hass_ws_client, ENERGY_COUNTED_TWICE)
    return [(each["way_out"], each["first"], each["second"], each["switch_ids"]) for each in reply["result"]["counted_twice"]]


async def test_a_switch_and_the_one_it_is_in(hass: HomeAssistant, hass_ws_client):
    await start_web_server(hass)
    house = await christmas_house(hass, tree={TRACK_ENERGY: True})
    await put_in_dashboard(hass, {"stat_consumption": CHRISTMAS_ENERGY}, {"stat_consumption": TREE_ENERGY})
    assert await counted_twice(hass, hass_ws_client) == [(SET_UPSTREAM, TREE, CHRISTMAS, [house.tree, house.christmas])]
    await put_in_dashboard(
        hass, {"stat_consumption": CHRISTMAS_ENERGY}, {"stat_consumption": TREE_ENERGY, "included_in_stat": CHRISTMAS_ENERGY}
    )
    assert await counted_twice(hass, hass_ws_client) == []


@pytest.mark.parametrize("saved", [
    pytest.param({
        "device_consumption": [{"stat_consumption": CHRISTMAS_ENERGY}, {"stat_consumption": TREE_ENERGY}],
        "device_consumption_gas": [{"stat_consumption": TREE_PLUG_ENERGY}],
    }, id="up to 2026.12"),
    pytest.param({
        "devices": [
            {"resource": "electricity", "stat_consumption": CHRISTMAS_ENERGY},
            {"resource": "gas", "stat_consumption": TREE_PLUG_ENERGY},
            {"resource": "electricity", "stat_consumption": TREE_ENERGY},
        ],
    }, id="from 2027.1"),
])
async def test_only_electricity_counts_however_home_assistant_saves_it(hass: HomeAssistant, hass_ws_client, saved):
    """Both ways of saving it, whichever Home Assistant runs this. Tree's plug would be a second pair if gas counted."""
    await start_web_server(hass)
    house = await christmas_house(hass, tree={TRACK_ENERGY: True})
    mock_component(hass, "energy")
    (await async_get_manager(hass)).data = saved
    assert await counted_twice(hass, hass_ws_client) == [(SET_UPSTREAM, TREE, CHRISTMAS, [house.tree, house.christmas])]


async def test_a_plugs_own_sensor_goes_by_the_name_it_has_in_the_dashboard(hass: HomeAssistant, hass_ws_client):
    await start_web_server(hass)
    house = await christmas_house(hass)
    await put_in_dashboard(
        hass, {"stat_consumption": CHRISTMAS_ENERGY}, {"stat_consumption": TREE_PLUG_ENERGY, "name": "Plug 4"},
        {"stat_consumption": "sensor.fridge_energy"},
    )
    assert await counted_twice(hass, hass_ws_client) == [(PLUGS_OWN, CHRISTMAS, "Plug 4", [house.christmas])]


async def test_powercalcs_energy_counts_twice_only_with_the_appliance_in_it(hass: HomeAssistant, hass_ws_client):
    await start_web_server(hass)
    house = await christmas_house(hass, tree={TRACK_ENERGY: True})
    powercalc = PowercalcOn(hass, house.tree_plug, appliance_power_sensor=house.tree_sensor)
    _power, device_energy = powercalc.add_estimate("tree_device_power")
    _power, total_energy = powercalc.add_totals("tree_total_power")
    await put_in_dashboard(hass, {"stat_consumption": TREE_ENERGY}, {"stat_consumption": device_energy})
    assert await counted_twice(hass, hass_ws_client) == []
    await put_in_dashboard(hass, {"stat_consumption": TREE_ENERGY}, {"stat_consumption": total_energy})
    assert await counted_twice(hass, hass_ws_client) == [(PLUGS_OWN, TREE, total_energy, [house.tree])]


async def test_powercalcs_energy_and_a_switch_that_uses_its_estimate(hass: HomeAssistant, hass_ws_client):
    await start_web_server(hass)
    house = await christmas_house(hass)
    heater, heater_energy = PowercalcOn(hass, house.tree_plug, fixed={"power": 50}).add_estimate("heater_power")
    await create_switch(hass, "Heater", [house.tree_plug], **{TRACK_ENERGY: True, POWER_SENSORS: [heater]})
    await put_in_dashboard(hass, {"stat_consumption": "sensor.heater_energy"}, {"stat_consumption": heater_energy})
    ((way_out, first, second, _ids),) = await counted_twice(hass, hass_ws_client)
    assert (way_out, first, second) == (PLUGS_OWN, "Heater", heater_energy)


async def test_powercalcs_energy_for_a_virtual_switch_that_uses_its_estimate(hass: HomeAssistant, hass_ws_client):
    """As the README says to set it up: Powercalc estimates for the virtual switch, not for its plug."""
    await start_web_server(hass)
    house = await christmas_house(hass)
    await create_switch(hass, "Heater", [house.tree_plug])
    estimate, energy = PowercalcOn(hass, "switch.heater", fixed={"power": 1500}).add_estimate("heater_estimate")
    await create_switch(hass, "Heating", [house.own_plug], **{TRACK_ENERGY: True, POWER_SENSORS: [estimate]})
    await put_in_dashboard(hass, {"stat_consumption": "sensor.heating_energy"}, {"stat_consumption": energy})
    ((way_out, first, second, _ids),) = await counted_twice(hass, hass_ws_client)
    assert (way_out, first, second) == (PLUGS_OWN, "Heating", energy)


async def test_two_switches_that_share_a_plug_are_fine(hass: HomeAssistant, hass_ws_client):
    await start_web_server(hass)
    house = await christmas_house(hass, tree={TRACK_ENERGY: True})
    await create_switch(hass, "Valentines", [house.tree_plug], **{TRACK_ENERGY: True, POWER_SENSORS: [house.tree_sensor]})
    await put_in_dashboard(hass, {"stat_consumption": TREE_ENERGY}, {"stat_consumption": "sensor.valentines_energy"})
    assert await counted_twice(hass, hass_ws_client) == []


async def test_two_switches_that_share_a_switch(hass: HomeAssistant, hass_ws_client):
    await start_web_server(hass)
    house = await christmas_house(hass)
    outdoor = await create_switch(hass, "Outdoor", [], **{VIRTUAL_SWITCHES: [house.porch], TRACK_ENERGY: True})
    await put_in_dashboard(hass, {"stat_consumption": CHRISTMAS_ENERGY}, {"stat_consumption": "sensor.outdoor_energy"})
    ((way_out, *_, switch_ids),) = await counted_twice(hass, hass_ws_client)
    assert way_out == REMOVE_ONE
    assert set(switch_ids) == {house.christmas, outdoor}


async def test_without_an_energy_dashboard_there_is_nothing_to_say(hass: HomeAssistant, hass_ws_client):
    await start_web_server(hass)
    await christmas_house(hass)
    assert await counted_twice(hass, hass_ws_client) == []
    mock_component(hass, "energy")  # there, but never set up
    assert await counted_twice(hass, hass_ws_client) == []
