"""Tests for the Edit setup form (Reconfigure on a virtual switch): the section menu, and saving one section."""

from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType

from custom_components.roleplug.settings_keys import (
    IN_SERVICE_BY_DATE,
    IN_SERVICE_FROM,
    IN_SERVICE_UNTIL,
    ICON,
    NAME,
    PLUGS,
    POWER_SENSORS,
    SHOWS_ON_WHEN,
    SHOWS_ON_WHEN_ANY_PLUG_IS_ON,
    TRACK_ENERGY,
)

from .fake_plugs import PLUG_A, PLUG_B, PLUG_C, add_fake_plugs
from .plug_devices import register_plug_with_sensors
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
    result = await open_edit_setup(hass, porch)
    assert result["type"] is FlowResultType.MENU
    assert result["menu_options"] == ["basics", "plugs", "virtual_switches", "power", "schedule_switch", "season"]
    assert PLUG_A in result["description_placeholders"]["plugs"]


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


PORCH_SCHEDULE = "switch.porch_lights_automatic_schedule"


async def test_schedule_section_names_the_toggle_to_check(hass: HomeAssistant):
    """The explanation shows the real entity id to put in an automation's condition."""
    await add_fake_plugs(hass, PLUG_A)
    porch = await create_switch(hass, PORCH, [PLUG_A])
    result = await open_section(hass, porch, "schedule_switch")
    assert result["description_placeholders"] == {"name": PORCH, "schedule_entity": PORCH_SCHEDULE}



# ── In service by date ────────────────────────────────────────────────────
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


def test_season_summary_puts_the_month_first() -> None:
    """US style, as the RolePlug page shows them: "Dec 1 to Jan 6"."""
    from custom_components.roleplug.edit_setup_form import EditSetupSteps

    assert EditSetupSteps.season_summary({IN_SERVICE_FROM: "12-01", IN_SERVICE_UNTIL: "01-06"}) == "Dec 1 to Jan 6"
    assert EditSetupSteps.season_summary({IN_SERVICE_FROM: "11-25"}) == "from Nov 25"
    assert EditSetupSteps.season_summary({IN_SERVICE_UNTIL: "02-29"}) == "until Feb 29"
