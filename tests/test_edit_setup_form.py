"""Tests for the Edit setup form (Reconfigure on a virtual switch): the section menu, and saving one section."""

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType, InvalidData
from homeassistant.helpers import entity_registry

from custom_components.roleplug.plug_choices import name_of_plug
from custom_components.roleplug.settings_keys import (
    ICON,
    IN_SERVICE_BY_DATE,
    IN_SERVICE_FROM,
    IN_SERVICE_UNTIL,
    NAME,
    NEVER,
    PLUGS,
    POWER_SENSORS,
    RUNNING_ABOVE_WATTS,
    RUNNING_FOR_SECONDS,
    SCHEDULE_SWITCH,
    SHOWS_ON_WHEN,
    SHOWS_ON_WHEN_ALL_PLUGS_ARE_ON,
    SHOWS_ON_WHEN_ANY_PLUG_IS_ON,
    STOPPED_FOR_SECONDS,
    TRACK_ENERGY,
    TRACK_RUNNING,
    VIRTUAL_SWITCHES,
    WARN_OFFLINE_AFTER,
)

from .fake_plugs import PLUG_A, PLUG_B, PLUG_C, add_fake_plugs
from .fake_plugs import POWER_SENSOR as FAKE_POWER_SENSOR
from .plug_devices import PowercalcOn, register_plug_with_sensors
from .roleplug_setup import (
    answer,
    create_switch,
    open_edit_setup,
    open_section,
    running_switch,
    settings_of,
    title_of,
)

PORCH = "Porch Lights"
TREE = "Tree"


async def test_edit_opens_on_a_menu_of_sections_with_summaries(hass: HomeAssistant):
    await add_fake_plugs(hass, PLUG_A, PLUG_B)
    porch = await create_switch(hass, PORCH, [PLUG_A, PLUG_B])
    hass.states.async_set(PLUG_A, "on", {"friendly_name": "Porch plug"})
    result = await open_edit_setup(hass, porch)
    assert result["type"] is FlowResultType.MENU
    assert result["menu_options"] == ["basics", "plugs", "virtual_switches", "power", "schedule_switch", "season", "offline"]
    assert result["description_placeholders"]["plugs"].startswith(f"Porch plug, {name_of_plug(hass, PLUG_B)}")


async def test_swapping_a_plug_keeps_every_other_setting(hass: HomeAssistant):
    await add_fake_plugs(hass, PLUG_A, PLUG_B, PLUG_C)
    porch = await create_switch(hass, PORCH, [PLUG_A, PLUG_B])
    result = await open_section(hass, porch, "plugs")
    result = await answer(hass, result, {PLUGS: [PLUG_A, PLUG_C], SHOWS_ON_WHEN: SHOWS_ON_WHEN_ANY_PLUG_IS_ON})
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.ABORT
    assert settings_of(hass, porch)[PLUGS] == [PLUG_A, PLUG_C]
    assert settings_of(hass, porch)[NAME] == PORCH


async def test_renaming_keeps_the_entity_id(hass: HomeAssistant):
    await add_fake_plugs(hass, PLUG_A)
    porch = await create_switch(hass, PORCH, [PLUG_A])
    result = await open_section(hass, porch, "basics")
    await answer(hass, result, {NAME: "Front Porch"})
    await hass.async_block_till_done()
    assert title_of(hass, porch) == "Front Porch"
    assert hass.states.get("switch.porch_lights") is not None


async def test_in_service_switch_cannot_take_a_plug_another_in_service_switch_uses(hass: HomeAssistant):
    await add_fake_plugs(hass, PLUG_A, PLUG_B)
    await create_switch(hass, PORCH, [PLUG_A])
    tree = await create_switch(hass, TREE, [PLUG_B])
    result = await open_section(hass, tree, "plugs")
    result = await answer(hass, result, {PLUGS: [PLUG_A], SHOWS_ON_WHEN: SHOWS_ON_WHEN_ANY_PLUG_IS_ON})
    assert result["errors"] == {PLUGS: "plug_is_in_service_elsewhere"}
    assert result["description_placeholders"] == {"plug": PLUG_A, "other_switch": PORCH, "this_switch": TREE}
    result = await answer(hass, result, {PLUGS: [PLUG_B], SHOWS_ON_WHEN: SHOWS_ON_WHEN_ANY_PLUG_IS_ON})
    assert result["type"] is FlowResultType.ABORT
    assert settings_of(hass, tree)[PLUGS] == [PLUG_B]


async def test_out_of_service_switch_can_add_a_plug_another_switch_uses(hass: HomeAssistant):
    await add_fake_plugs(hass, PLUG_A, PLUG_B)
    await create_switch(hass, PORCH, [PLUG_A])
    tree = await create_switch(hass, TREE, [PLUG_B])
    running_switch(hass, tree).set_in_service(False)
    result = await open_section(hass, tree, "plugs")
    result = await answer(hass, result, {PLUGS: [PLUG_A, PLUG_B], SHOWS_ON_WHEN: SHOWS_ON_WHEN_ANY_PLUG_IS_ON})
    assert result["type"] is FlowResultType.ABORT


async def test_cannot_rename_to_another_switchs_name(hass: HomeAssistant):
    await add_fake_plugs(hass, PLUG_A, PLUG_B)
    await create_switch(hass, PORCH, [PLUG_A])
    tree = await create_switch(hass, TREE, [PLUG_B])
    result = await open_section(hass, tree, "basics")
    result = await answer(hass, result, {NAME: PORCH})
    assert result["errors"] == {NAME: "name_is_taken"}
    result = await answer(hass, result, {NAME: "Christmas Tree"})
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.ABORT
    assert title_of(hass, tree) == "Christmas Tree"


async def test_name_cannot_be_emptied(hass: HomeAssistant):
    await add_fake_plugs(hass, PLUG_A)
    porch = await create_switch(hass, PORCH, [PLUG_A])
    result = await open_section(hass, porch, "basics")
    result = await answer(hass, result, {NAME: "  "})
    assert result["errors"] == {NAME: "name_is_empty"}
    result = await answer(hass, result, {NAME: PORCH})
    assert result["type"] is FlowResultType.ABORT
    assert title_of(hass, porch) == PORCH


PINE_TREE_ICON = "mdi:pine-tree"
STRING_LIGHTS_ICON = "mdi:string-lights"
ICON_ATTRIBUTE = "icon"
PORCH_SWITCH = "switch.porch_lights"


async def test_basics_can_change_the_icon(hass: HomeAssistant):
    await add_fake_plugs(hass, PLUG_A)
    porch = await create_switch(hass, PORCH, [PLUG_A], **{ICON: STRING_LIGHTS_ICON})
    result = await open_section(hass, porch, "basics")
    await answer(hass, result, {NAME: PORCH, ICON: PINE_TREE_ICON})
    await hass.async_block_till_done()
    assert hass.states.get(PORCH_SWITCH).attributes[ICON_ATTRIBUTE] == PINE_TREE_ICON


async def test_emptying_the_icon_goes_back_to_the_standard_one(hass: HomeAssistant):
    await add_fake_plugs(hass, PLUG_A)
    porch = await create_switch(hass, PORCH, [PLUG_A], **{ICON: STRING_LIGHTS_ICON})
    result = await open_section(hass, porch, "basics")
    await answer(hass, result, {NAME: PORCH})
    await hass.async_block_till_done()
    assert ICON not in settings_of(hass, porch)
    assert ICON_ATTRIBUTE not in hass.states.get(PORCH_SWITCH).attributes


DEHUMIDIFIER = "Dehumidifier"


def suggested_value(result, field: str):
    """What a form field is pre-filled with."""
    for key in result["data_schema"].schema:
        if key == field:
            return (key.description or {}).get("suggested_value")
    return None


async def test_power_section_suggests_the_plugs_own_power_sensor(hass: HomeAssistant):
    plug, power_sensor, _energy_sensor = register_plug_with_sensors(hass, "plug_d")
    dehumidifier = await create_switch(hass, DEHUMIDIFIER, [plug])
    result = await open_section(hass, dehumidifier, "power")
    assert suggested_value(result, POWER_SENSORS) == [power_sensor]


async def test_power_summary_lists_every_sensor(hass: HomeAssistant):
    first_plug, first_sensor, _first_energy = register_plug_with_sensors(hass, "plug_d")
    second_plug, second_sensor, _second_energy = register_plug_with_sensors(hass, "plug_e")
    dehumidifier = await create_switch(
        hass, DEHUMIDIFIER, [first_plug, second_plug],
        **{TRACK_ENERGY: True, POWER_SENSORS: [first_sensor, second_sensor]},
    )
    result = await open_edit_setup(hass, dehumidifier)
    assert f"{first_sensor}, {second_sensor}" in result["description_placeholders"]["power"]


async def test_power_section_suggests_every_plugs_own_power_sensor(hass: HomeAssistant):
    first_plug, first_sensor, _first_energy = register_plug_with_sensors(hass, "plug_d")
    second_plug, second_sensor, _second_energy = register_plug_with_sensors(hass, "plug_e")
    dehumidifier = await create_switch(hass, DEHUMIDIFIER, [first_plug, second_plug])
    result = await open_section(hass, dehumidifier, "power")
    assert suggested_value(result, POWER_SENSORS) == [first_sensor, second_sensor]


async def test_sensors_chosen_before_stay_chosen_whatever_is_suggested_now(hass: HomeAssistant):
    """Even Powercalc's beside the plug's own, which count some power twice: that's for people to change."""
    plug, own, _energy = register_plug_with_sensors(hass, "plug_d")
    device_power, _energy = PowercalcOn(hass, plug, appliance_power_sensor=own).add_estimate("device_power")
    chosen = {TRACK_ENERGY: True, POWER_SENSORS: [own, device_power]}
    dehumidifier = await create_switch(hass, DEHUMIDIFIER, [plug], **chosen)
    result = await open_section(hass, dehumidifier, "plugs")
    await answer(hass, result, {PLUGS: [plug], SHOWS_ON_WHEN: SHOWS_ON_WHEN_ANY_PLUG_IS_ON})
    await hass.async_block_till_done()
    assert settings_of(hass, dehumidifier)[POWER_SENSORS] == [own, device_power]
    result = await open_section(hass, dehumidifier, "power")
    assert suggested_value(result, POWER_SENSORS) == [own, device_power]


async def test_running_needs_a_power_sensor(hass: HomeAssistant):
    await add_fake_plugs(hass, PLUG_A)
    dehumidifier = await create_switch(hass, DEHUMIDIFIER, [PLUG_A])
    result = await open_section(hass, dehumidifier, "power")
    running = {TRACK_RUNNING: True, TRACK_ENERGY: False, RUNNING_ABOVE_WATTS: 20, RUNNING_FOR_SECONDS: 5, STOPPED_FOR_SECONDS: 0}
    result = await answer(hass, result, running)
    assert result["errors"] == {POWER_SENSORS: "no_power_sensor_chosen"}
    result = await answer(hass, result, {**running, POWER_SENSORS: [FAKE_POWER_SENSOR]})
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.ABORT
    menu = await open_edit_setup(hass, dehumidifier)
    assert menu["description_placeholders"]["power"] == f"running above 20 W for 5 s, from {FAKE_POWER_SENSOR}"
    result = await open_section(hass, dehumidifier, "power")
    await answer(hass, result, {**running, POWER_SENSORS: [FAKE_POWER_SENSOR], STOPPED_FOR_SECONDS: 180})
    await hass.async_block_till_done()
    menu = await open_edit_setup(hass, dehumidifier)
    assert "for 5 s until it's below that for 180 s" in menu["description_placeholders"]["power"]


PORCH_SCHEDULE = "switch.porch_lights_automatic_schedule"


async def test_schedule_section_adds_and_then_names_the_toggle(hass: HomeAssistant):
    await add_fake_plugs(hass, PLUG_A)
    porch = await create_switch(hass, PORCH, [PLUG_A])
    result = await open_section(hass, porch, "schedule_switch")
    result = await answer(hass, result, {SCHEDULE_SWITCH: True})
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.ABORT
    assert hass.states.get(PORCH_SCHEDULE) is not None
    entity_registry.async_get(hass).async_update_entity(PORCH_SCHEDULE, new_entity_id="switch.porch_timer")
    await hass.async_block_till_done()
    result = await open_section(hass, porch, "schedule_switch")
    assert result["description_placeholders"]["schedule_entity"] == "switch.porch_timer"


async def test_schedule_section_names_the_toggle_to_check(hass: HomeAssistant):
    """The explanation shows the real entity id to put in an automation's condition."""
    await add_fake_plugs(hass, PLUG_A)
    porch = await create_switch(hass, PORCH, [PLUG_A])
    result = await open_section(hass, porch, "schedule_switch")
    assert result["description_placeholders"] == {"name": PORCH, "schedule_entity": PORCH_SCHEDULE}



# ── In service dates ────────────────────────────────────────────────────
SEASON = "season"
PICKED_START = "2026-12-01"
PICKED_END = "2027-01-06"
PICKED_LEAP_DAY = "2028-02-29"


async def test_in_service_by_date_keeps_the_month_and_day(hass: HomeAssistant):
    await add_fake_plugs(hass, PLUG_A)
    porch = await create_switch(hass, PORCH, [PLUG_A])
    result = await open_section(hass, porch, SEASON)
    await answer(hass, result, {IN_SERVICE_BY_DATE: True, IN_SERVICE_FROM: PICKED_START, IN_SERVICE_UNTIL: PICKED_END})
    await hass.async_block_till_done()
    assert settings_of(hass, porch)[IN_SERVICE_FROM] == "12-01"
    assert settings_of(hass, porch)[IN_SERVICE_UNTIL] == "01-06"


async def test_turning_in_service_by_date_off_forgets_the_dates(hass: HomeAssistant):
    await add_fake_plugs(hass, PLUG_A)
    porch = await create_switch(hass, PORCH, [PLUG_A], **{IN_SERVICE_FROM: "12-01", IN_SERVICE_UNTIL: "01-06"})
    result = await open_section(hass, porch, SEASON)
    await answer(hass, result, {IN_SERVICE_BY_DATE: False})
    await hass.async_block_till_done()
    assert IN_SERVICE_FROM not in settings_of(hass, porch)
    assert IN_SERVICE_UNTIL not in settings_of(hass, porch)


async def test_in_service_by_date_can_have_only_a_first_day_even_29_february(hass: HomeAssistant):
    await add_fake_plugs(hass, PLUG_A)
    porch = await create_switch(hass, PORCH, [PLUG_A])
    result = await open_section(hass, porch, SEASON)
    await answer(hass, result, {IN_SERVICE_BY_DATE: True, IN_SERVICE_FROM: PICKED_LEAP_DAY})
    await hass.async_block_till_done()
    assert settings_of(hass, porch)[IN_SERVICE_FROM] == "02-29"
    assert IN_SERVICE_UNTIL not in settings_of(hass, porch)


async def test_in_service_by_date_needs_at_least_one_date(hass: HomeAssistant):
    await add_fake_plugs(hass, PLUG_A)
    porch = await create_switch(hass, PORCH, [PLUG_A])
    result = await open_section(hass, porch, SEASON)
    result = await answer(hass, result, {IN_SERVICE_BY_DATE: True})
    assert result["errors"] == {IN_SERVICE_FROM: "season_needs_a_date"}
    result = await answer(hass, result, {IN_SERVICE_BY_DATE: True, IN_SERVICE_FROM: PICKED_START})
    assert result["type"] is FlowResultType.ABORT
    assert settings_of(hass, porch)[IN_SERVICE_FROM] == "12-01"


def test_season_summary_puts_the_month_first() -> None:
    """US style, as the RolePlug page shows them: "Dec 1 to Jan 6"."""
    from custom_components.roleplug.edit_setup_form import EditSetupSteps

    assert EditSetupSteps.season_summary({IN_SERVICE_FROM: "12-01", IN_SERVICE_UNTIL: "01-06"}) == "Dec 1 to Jan 6"
    assert EditSetupSteps.season_summary({IN_SERVICE_FROM: "11-25"}) == "from Nov 25"
    assert EditSetupSteps.season_summary({IN_SERVICE_UNTIL: "02-29"}) == "until Feb 29"
    assert EditSetupSteps.season_summary({IN_SERVICE_FROM: "13-45"}) == "off"  # can't be read


async def test_emptying_a_number_is_refused_not_saved_as_zero(hass: HomeAssistant):
    await add_fake_plugs(hass, PLUG_A)
    numbers = {RUNNING_ABOVE_WATTS: 20, RUNNING_FOR_SECONDS: 5, STOPPED_FOR_SECONDS: 180}
    dehumidifier = await create_switch(hass, DEHUMIDIFIER, [PLUG_A], **numbers)
    for emptied in numbers:
        others = {key: number for key, number in numbers.items() if key != emptied}  # an empty field isn't sent
        result = await open_section(hass, dehumidifier, "power")
        with pytest.raises(InvalidData):
            await answer(hass, result, {TRACK_RUNNING: False, TRACK_ENERGY: False, **others})
        assert settings_of(hass, dehumidifier)[emptied] == numbers[emptied]


async def summaries_of(hass: HomeAssistant, switch_id: str) -> dict[str, str]:
    return (await open_edit_setup(hass, switch_id))["description_placeholders"]


async def test_the_menu_sums_up_a_switch_with_everything_changed(hass: HomeAssistant):
    await add_fake_plugs(hass, PLUG_A, PLUG_B)
    hass.states.async_set(PLUG_A, "on", {"friendly_name": "Porch plug"})
    hass.states.async_set(PLUG_B, "on", {"friendly_name": "Tree plug"})
    porch = await create_switch(hass, PORCH, [PLUG_A, PLUG_B], **{SHOWS_ON_WHEN: SHOWS_ON_WHEN_ALL_PLUGS_ARE_ON, WARN_OFFLINE_AFTER: NEVER})
    await create_switch(hass, TREE, [PLUG_B])
    shown = await summaries_of(hass, porch)
    assert shown["plugs"] == "Porch plug, Tree plug (on when all are on)"
    assert shown["offline"] == "never warn"
    assert shown["shared_plugs"] == "Porch Lights (in service), Tree"


async def test_the_menu_sums_up_a_switch_with_everything_left_as_it_was(hass: HomeAssistant):
    await add_fake_plugs(hass, PLUG_A)
    hass.states.async_set(PLUG_A, "on", {"friendly_name": "Porch plug"})
    porch = await create_switch(hass, PORCH, [PLUG_A])
    shown = await summaries_of(hass, porch)
    assert shown["plugs"] == "Porch plug", "with one plug, any and all are the same"
    assert shown["offline"] == "warn after 24 h"
    assert (shown["shared_plugs"], shown["virtual_switches"], shown["power"]) == ("not shared", "none", "off")


async def test_the_menu_names_the_switches_in_it_and_what_is_tracked(hass: HomeAssistant):
    await add_fake_plugs(hass, PLUG_A)
    tree = await create_switch(hass, TREE, [PLUG_A])
    porch = await create_switch(hass, PORCH, [], **{VIRTUAL_SWITCHES: [tree], TRACK_ENERGY: True})
    shown = await summaries_of(hass, porch)
    assert shown["virtual_switches"] == TREE
    assert shown["power"].startswith("energy use, from ")


async def test_how_long_a_plug_may_be_offline_is_saved(hass: HomeAssistant):
    await add_fake_plugs(hass, PLUG_A)
    porch = await create_switch(hass, PORCH, [PLUG_A])
    result = await open_section(hass, porch, "offline")
    assert result["description_placeholders"] == {"name": PORCH}
    result = await answer(hass, result, {WARN_OFFLINE_AFTER: NEVER})
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.ABORT
    assert settings_of(hass, porch)[WARN_OFFLINE_AFTER] == NEVER


@pytest.mark.parametrize(("dates", "by_date"), [({IN_SERVICE_FROM: "12-01"}, True), ({IN_SERVICE_UNTIL: "01-06"}, True), ({}, False)])
async def test_one_date_is_enough_to_open_with_in_service_by_date_on(hass: HomeAssistant, dates, by_date):
    await add_fake_plugs(hass, PLUG_A)
    porch = await create_switch(hass, PORCH, [PLUG_A], **dates)
    assert suggested_value(await open_section(hass, porch, SEASON), IN_SERVICE_BY_DATE) is by_date
