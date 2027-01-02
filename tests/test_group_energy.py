"""End-to-end tests: a virtual switch adds up the power of the virtual switches in it.
Christmas holds Tree (plug A) and Porch (plug C)."""

import pytest
from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry

from custom_components.roleplug.group_power import power_that_counts
from custom_components.roleplug.panel_api import (
    PLUG_POWER_SENSORS,
    SWITCH_DETAILS,
    UPDATE_SWITCH,
)
from custom_components.roleplug.settings_keys import (
    PLUGS,
    POWER_SENSORS,
    TRACK_ENERGY,
    TRACK_RUNNING,
    VIRTUAL_SWITCHES,
)

from .fake_plugs import TURN_OFF, TURN_ON, add_fake_plugs, set_power
from .plug_devices import register_plug_with_sensors
from .roleplug_setup import (
    answer,
    change_switch,
    create_switch,
    open_edit_setup,
    open_section,
    remove_switch,
    running_switch,
    settings_of,
)
from .test_groups_as_plugs import GROUP, add_group, press, state_of
from .test_panel import ask, start_web_server
from .test_whole_switch import ONE_HOUR

CHRISTMAS, TREE, PORCH, OUTDOOR = "Christmas", "Tree", "Porch", "Outdoor"
CHRISTMAS_POWER, CHRISTMAS_ENERGY = "sensor.christmas_power", "sensor.christmas_energy"
CHRISTMAS_IN_SERVICE = "switch.christmas_in_service"
TREE_SWITCH, TREE_IN_SERVICE, TREE_POWER = "switch.tree", "switch.tree_in_service", "sensor.tree_power"
TREE_WATTS, PORCH_WATTS, OWN_WATTS = 600, 400, 50
ALL_WATTS = TREE_WATTS + PORCH_WATTS
CHANGED_WATTS = 100
WATTS_PER_KILOWATT = 1000


class House:
    """The plugs and their sensors, and the switches' ids."""

    def __init__(self, hass: HomeAssistant) -> None:
        self.tree_plug, self.tree_sensor, _ = register_plug_with_sensors(hass, "tree_plug")
        self.porch_plug, self.porch_sensor, _ = register_plug_with_sensors(hass, "porch_plug")
        self.own_plug, self.own_sensor, _ = register_plug_with_sensors(hass, "own_plug")
        self.tree = self.porch = self.christmas = ""


async def christmas_house(hass: HomeAssistant, tree: dict | None = None, **christmas) -> House:
    house = House(hass)
    for plug in (house.tree_plug, house.porch_plug, house.own_plug):
        hass.states.async_set(plug, "on")
    await set_power(hass, house.tree_sensor, TREE_WATTS)
    await set_power(hass, house.porch_sensor, PORCH_WATTS)
    await set_power(hass, house.own_sensor, OWN_WATTS)
    house.tree = await create_switch(hass, TREE, [house.tree_plug], **(tree or {}))
    house.porch = await create_switch(hass, PORCH, [house.porch_plug])
    house.christmas = await create_switch(
        hass, CHRISTMAS, christmas.pop(PLUGS, []),
        **{VIRTUAL_SWITCHES: [house.tree, house.porch], TRACK_ENERGY: True, **christmas},
    )
    return house


def watts_of(hass: HomeAssistant) -> float:
    return float(state_of(hass, CHRISTMAS_POWER))


def kilowatt_hours_of(hass: HomeAssistant) -> float:
    return float(state_of(hass, CHRISTMAS_ENERGY))


# ── What it adds up ───────────────────────────────────────────────────────
async def test_it_adds_up_the_switches_in_it_even_if_they_do_not_track_power(hass: HomeAssistant):
    await christmas_house(hass)
    assert watts_of(hass) == ALL_WATTS


async def test_its_own_sensors_are_added_too(hass: HomeAssistant):
    house = await christmas_house(hass)
    await change_switch(hass, house.christmas, **{PLUGS: [house.own_plug], POWER_SENSORS: [house.own_sensor]})
    assert watts_of(hass) == ALL_WATTS + OWN_WATTS


async def test_a_sensor_chosen_for_a_switch_is_used_instead_of_its_plugs_own(hass: HomeAssistant):
    chosen = "sensor.whole_circuit"
    await set_power(hass, chosen, CHANGED_WATTS)
    await christmas_house(hass, tree={POWER_SENSORS: [chosen], TRACK_ENERGY: True})
    assert watts_of(hass) == CHANGED_WATTS + PORCH_WATTS


async def test_a_change_in_power_inside_it_is_followed(hass: HomeAssistant):
    house = await christmas_house(hass)
    await set_power(hass, house.tree_sensor, CHANGED_WATTS)
    assert watts_of(hass) == CHANGED_WATTS + PORCH_WATTS
    await set_power(hass, house.porch_sensor, STATE_UNAVAILABLE)
    assert watts_of(hass) == CHANGED_WATTS


async def test_switches_deeper_down_count_and_each_sensor_counts_once(hass: HomeAssistant):
    house = await christmas_house(hass)
    outdoor = await create_switch(hass, OUTDOOR, [], **{VIRTUAL_SWITCHES: [house.tree, house.porch]})
    await change_switch(hass, house.christmas, **{VIRTUAL_SWITCHES: [outdoor]})
    assert watts_of(hass) == ALL_WATTS
    await change_switch(hass, house.christmas, **{VIRTUAL_SWITCHES: [outdoor, house.tree]})
    assert watts_of(hass) == ALL_WATTS


async def test_a_plug_assigned_directly_and_through_a_switch_in_it_counts_once(hass: HomeAssistant):
    """The page doesn't offer this, but an edited Home Assistant group can lead to it."""
    house = await christmas_house(hass)
    await change_switch(hass, house.christmas, **{PLUGS: [house.tree_plug], POWER_SENSORS: [house.tree_sensor]})
    assert watts_of(hass) == ALL_WATTS


async def test_a_loop_does_no_harm(hass: HomeAssistant):
    house = await christmas_house(hass)
    await change_switch(hass, house.tree, **{VIRTUAL_SWITCHES: [house.christmas]})
    assert watts_of(hass) == ALL_WATTS


async def test_a_virtual_switch_in_a_home_assistant_group_counts(hass: HomeAssistant):
    house = await christmas_house(hass)
    await add_group(hass, GROUP, [TREE_SWITCH])
    await change_switch(hass, house.christmas, **{VIRTUAL_SWITCHES: [], PLUGS: [GROUP]})
    assert watts_of(hass) == TREE_WATTS


async def test_choosing_a_switchs_power_as_a_sensor_does_not_count_it_twice(hass: HomeAssistant):
    """Its Power entity shows the same watts RolePlug already adds."""
    house = await christmas_house(hass, tree={POWER_SENSORS: [], TRACK_ENERGY: True})
    await change_switch(hass, house.tree, **{POWER_SENSORS: [house.tree_sensor]})
    assert float(state_of(hass, TREE_POWER)) == TREE_WATTS
    await change_switch(hass, house.christmas, **{POWER_SENSORS: [TREE_POWER]})
    assert watts_of(hass) == ALL_WATTS


async def test_only_its_own_outlet_of_a_power_strip_counts(hass: HomeAssistant):
    """The strip is one device; the switch in it uses one outlet and tracks nothing itself."""
    house = await christmas_house(hass)
    strip = entity_registry.async_get(hass).async_get(house.tree_plug)
    for domain, name, device_class in (("switch", "tree_plug_2", None), ("sensor", "tree_plug_2_power", "power")):
        entity_registry.async_get(hass).async_get_or_create(
            domain, strip.platform, name, device_id=strip.device_id, suggested_object_id=name, original_device_class=device_class
        )
    await set_power(hass, "sensor.tree_plug_2_power", CHANGED_WATTS)
    await change_switch(hass, house.christmas, **{VIRTUAL_SWITCHES: [house.tree]})
    assert watts_of(hass) == TREE_WATTS


# ── In and out of service ─────────────────────────────────────────────────
async def test_a_switch_out_of_service_is_not_counted_until_it_is_back(hass: HomeAssistant):
    await christmas_house(hass)
    await press(hass, TURN_OFF, TREE_IN_SERVICE)
    assert watts_of(hass) == PORCH_WATTS
    await press(hass, TURN_ON, TREE_IN_SERVICE)
    assert watts_of(hass) == ALL_WATTS


async def test_that_is_noticed_even_if_its_plug_is_offline(hass: HomeAssistant):
    """Then the switch itself is unavailable both before and after, so its state says nothing."""
    house = await christmas_house(hass)
    hass.states.async_set(house.tree_plug, STATE_UNAVAILABLE)
    await hass.async_block_till_done()
    await press(hass, TURN_OFF, TREE_IN_SERVICE)
    assert watts_of(hass) == PORCH_WATTS


async def test_a_plug_that_changes_hands_is_counted_once(hass: HomeAssistant):
    """Two switches side by side share a plug; only the one in service counts."""
    house = await christmas_house(hass)
    valentines = await create_switch(hass, "Valentines", [house.tree_plug])
    await change_switch(hass, house.christmas, **{VIRTUAL_SWITCHES: [house.tree, valentines]})
    assert watts_of(hass) == TREE_WATTS


# ── The energy total ──────────────────────────────────────────────────────
async def test_energy_counts_what_is_in_service_and_when(hass: HomeAssistant, freezer):
    await christmas_house(hass)
    freezer.tick(ONE_HOUR)
    await press(hass, TURN_OFF, TREE_IN_SERVICE)
    assert kilowatt_hours_of(hass) == pytest.approx(ALL_WATTS / WATTS_PER_KILOWATT)
    freezer.tick(ONE_HOUR)
    await press(hass, TURN_OFF, CHRISTMAS_IN_SERVICE)
    so_far = (ALL_WATTS + PORCH_WATTS) / WATTS_PER_KILOWATT
    freezer.tick(ONE_HOUR)
    await press(hass, TURN_ON, CHRISTMAS_IN_SERVICE)
    assert kilowatt_hours_of(hass) == pytest.approx(so_far)


async def test_the_total_carries_on_when_what_is_in_it_changes(hass: HomeAssistant, freezer):
    house = await christmas_house(hass)
    freezer.tick(ONE_HOUR)
    await set_power(hass, house.tree_sensor, 0)
    total = kilowatt_hours_of(hass)
    assert total == pytest.approx(ALL_WATTS / WATTS_PER_KILOWATT)
    await change_switch(hass, house.christmas, **{VIRTUAL_SWITCHES: [house.porch]})
    assert kilowatt_hours_of(hass) == pytest.approx(total)
    await remove_switch(hass, house.porch)
    assert kilowatt_hours_of(hass) == pytest.approx(total)
    assert state_of(hass, CHRISTMAS_POWER) == STATE_UNAVAILABLE


# ── Saving ────────────────────────────────────────────────────────────────
async def save(hass: HomeAssistant, hass_ws_client, switch_id: str, **settings) -> dict:
    return (await ask(hass, hass_ws_client, UPDATE_SWITCH, switch_id=switch_id, settings=settings))["result"]


async def test_it_can_track_energy_without_sensors_of_its_own(hass: HomeAssistant, hass_ws_client):
    await start_web_server(hass)
    house = await christmas_house(hass, **{TRACK_ENERGY: False})
    assert await save(hass, hass_ws_client, house.christmas, **{TRACK_ENERGY: True}) == {"saved": True}
    await hass.async_block_till_done()
    assert watts_of(hass) == ALL_WATTS


async def test_it_can_not_if_nothing_in_it_measures_power(hass: HomeAssistant, hass_ws_client):
    await start_web_server(hass)
    await add_fake_plugs(hass, "switch.plain")
    plain = await create_switch(hass, "Plain", ["switch.plain"])
    group = await create_switch(hass, "Group", [], **{VIRTUAL_SWITCHES: [plain]})
    assert "problems" in await save(hass, hass_ws_client, group, **{TRACK_ENERGY: True})


async def test_emptying_it_for_the_winter_keeps_its_total(hass: HomeAssistant, hass_ws_client):
    """The page sends every setting along, so tracking with nothing left to read must stay allowed."""
    await start_web_server(hass)
    house = await christmas_house(hass)
    everything = {VIRTUAL_SWITCHES: [], TRACK_ENERGY: True, TRACK_RUNNING: False, POWER_SENSORS: None}
    for _ in range(2):  # then again, changing something else
        assert await save(hass, hass_ws_client, house.christmas, **everything) == {"saved": True}
        await hass.async_block_till_done()
    assert hass.states.get(CHRISTMAS_ENERGY) is not None


async def test_the_edit_form_says_what_is_already_counted(hass: HomeAssistant):
    house = await christmas_house(hass, tree={TRACK_ENERGY: True})
    menu = await open_edit_setup(hass, house.christmas)
    assert "the assigned virtual switches" in menu["description_placeholders"]["power"]
    form = await open_section(hass, house.christmas, "power")
    assert "This total includes the virtual switch **Tree**." in form["description_placeholders"]["already_counted"]
    form = await open_section(hass, house.tree, "power")
    assert "The virtual switch **Christmas** includes this total." in form["description_placeholders"]["already_counted"]
    assert "set the *Upstream device* of Tree to **Christmas** there." in form["description_placeholders"]["already_counted"]
    await create_switch(hass, OUTDOOR, [], **{VIRTUAL_SWITCHES: [house.tree], TRACK_ENERGY: True})
    form = await open_section(hass, house.tree, "power")
    assert "to one of them there." in form["description_placeholders"]["already_counted"]
    form = await open_section(hass, house.porch, "power")
    assert "Tree" not in form["description_placeholders"]["already_counted"]


async def test_the_edit_form_can_turn_it_on(hass: HomeAssistant):
    house = await christmas_house(hass, **{TRACK_ENERGY: False})
    form = await open_section(hass, house.christmas, "power")
    result = await answer(hass, form, {
        TRACK_RUNNING: False, TRACK_ENERGY: True, "running_above_watts": 20, "running_for_seconds": 5, "stopped_for_seconds": 0,
    })
    assert result["type"] == "abort"
    assert settings_of(hass, house.christmas)[TRACK_ENERGY] is True


# ── A Power sensor that counts the switch itself ──────────────────────────

async def test_its_own_power_chosen_as_a_sensor_is_ignored(hass: HomeAssistant):
    """It would add its own total to itself again and again."""
    house = await christmas_house(hass, tree={TRACK_ENERGY: True})
    await change_switch(hass, house.tree, **{POWER_SENSORS: [house.tree_sensor, TREE_POWER]})
    await set_power(hass, house.tree_sensor, CHANGED_WATTS)
    assert float(state_of(hass, TREE_POWER)) == CHANGED_WATTS


async def test_the_power_of_a_group_it_is_in_is_ignored(hass: HomeAssistant):
    house = await christmas_house(hass, tree={TRACK_ENERGY: True})
    await change_switch(hass, house.tree, **{POWER_SENSORS: [house.tree_sensor, CHRISTMAS_POWER]})
    await set_power(hass, house.tree_sensor, CHANGED_WATTS)
    assert float(state_of(hass, TREE_POWER)) == CHANGED_WATTS
    assert watts_of(hass) == CHANGED_WATTS + PORCH_WATTS


async def test_two_switches_that_read_each_other_do_not_add_up_forever(hass: HomeAssistant):
    house = await christmas_house(hass, tree={TRACK_ENERGY: True}, **{VIRTUAL_SWITCHES: [], PLUGS: []})
    await change_switch(hass, house.tree, **{POWER_SENSORS: [house.tree_sensor]})
    await change_switch(hass, house.christmas, **{POWER_SENSORS: [house.own_sensor, TREE_POWER]})
    assert watts_of(hass) == OWN_WATTS + TREE_WATTS
    await change_switch(hass, house.tree, **{POWER_SENSORS: [house.tree_sensor, CHRISTMAS_POWER]})
    await set_power(hass, house.tree_sensor, CHANGED_WATTS)
    assert float(state_of(hass, TREE_POWER)) == CHANGED_WATTS
    assert watts_of(hass) == OWN_WATTS


async def test_the_edit_form_does_not_offer_power_that_counts_the_switch_itself(hass: HomeAssistant):
    house = await christmas_house(hass, tree={TRACK_ENERGY: True})
    await change_switch(hass, house.tree, **{POWER_SENSORS: [house.tree_sensor, TREE_POWER]})
    form = await open_section(hass, house.tree, "power")
    (field,) = [key for key in form["data_schema"].schema if key == POWER_SENSORS]
    assert field.description["suggested_value"] == [house.tree_sensor]
    assert set(form["data_schema"].schema[field].config["exclude_entities"]) == {TREE_POWER, CHRISTMAS_POWER}


async def test_the_edit_form_suggests_the_plugs_own_sensor_if_only_its_own_power_was_chosen(hass: HomeAssistant):
    house = await christmas_house(hass, tree={TRACK_ENERGY: True})
    await change_switch(hass, house.tree, **{POWER_SENSORS: [TREE_POWER]})
    form = await open_section(hass, house.tree, "power")
    (field,) = [key for key in form["data_schema"].schema if key == POWER_SENSORS]
    assert field.description["suggested_value"] == [house.tree_sensor]


# ── What the page is told ─────────────────────────────────────────────────
async def test_the_page_learns_what_the_switches_measure_and_what_is_counted_twice(hass: HomeAssistant, hass_ws_client):
    await start_web_server(hass)
    house = await christmas_house(hass, tree={TRACK_ENERGY: True})
    await press(hass, TURN_OFF, "switch.porch_in_service")
    reply = (await ask(hass, hass_ws_client, PLUG_POWER_SENSORS, plugs=[house.own_plug], virtual_switches=[house.tree, house.porch], switch_id=house.christmas))["result"]
    expected = {
        "sensors": [house.tree_sensor, house.porch_sensor],
        "in_service_sensors": [house.tree_sensor],
        "energy_inside": [TREE],
        "energy_above": [],
        "counts_this_one": [CHRISTMAS_POWER],
    }
    assert reply == {"sensors": [house.own_sensor], "from_switches": expected}
    details = (await ask(hass, hass_ws_client, SWITCH_DETAILS, switch_id=house.christmas))["result"]
    assert details["power_from_switches"] == expected
    details = (await ask(hass, hass_ws_client, SWITCH_DETAILS, switch_id=house.tree))["result"]
    assert details["power_from_switches"]["energy_above"] == [CHRISTMAS]
    assert details["power_from_switches"]["counts_this_one"] == [CHRISTMAS_POWER, TREE_POWER]
    assert details["power_from_switches"]["sensors"] == []


async def test_power_that_counts_the_switch_itself_is_known_while_it_is_put_away(hass: HomeAssistant):
    house = await christmas_house(hass, tree={TRACK_ENERGY: True})
    running_switch(hass, house.tree).set_in_service(False)
    await hass.async_block_till_done()
    assert power_that_counts(hass, house.tree) == [CHRISTMAS_POWER, TREE_POWER]
