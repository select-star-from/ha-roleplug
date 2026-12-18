"""Tests for the Edit setup form: the section menu, and saving one section."""

from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.virtual_switches.settings_keys import (
    DEFAULT_SETTINGS,
    DOMAIN,
    NAME,
    PLUGS,
    SHOW_AS,
    SHOW_AS_SWITCH,
    SHOWS_ON_WHEN,
    SHOWS_ON_WHEN_ANY_PLUG_IS_ON,
)

from .fake_plugs import PLUG_A, PLUG_B, PLUG_C, add_fake_plugs

PORCH = "Porch Lights"
TREE = "Tree"


async def create_switch(hass: HomeAssistant, name: str, plugs: list[str]) -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=DOMAIN,
        title=name,
        data={SHOW_AS: SHOW_AS_SWITCH},
        options={**DEFAULT_SETTINGS, NAME: name, PLUGS: plugs},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def open_section(hass: HomeAssistant, entry: MockConfigEntry, section: str):
    result = await hass.config_entries.options.async_init(entry.entry_id)
    return await hass.config_entries.options.async_configure(result["flow_id"], {"next_step_id": section})


async def test_edit_opens_on_a_menu_of_sections_with_summaries(hass: HomeAssistant):
    await add_fake_plugs(hass, PLUG_A, PLUG_B)
    entry = await create_switch(hass, PORCH, [PLUG_A, PLUG_B])
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.MENU
    assert result["menu_options"] == ["basics", "plugs", "power_monitoring", "schedule_switch"]
    assert PLUG_A in result["description_placeholders"]["plugs"]


async def test_swapping_a_plug_keeps_every_other_setting(hass: HomeAssistant):
    await add_fake_plugs(hass, PLUG_A, PLUG_B, PLUG_C)
    entry = await create_switch(hass, PORCH, [PLUG_A, PLUG_B])
    result = await open_section(hass, entry, "plugs")
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {PLUGS: [PLUG_A, PLUG_C], SHOWS_ON_WHEN: SHOWS_ON_WHEN_ANY_PLUG_IS_ON}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options[PLUGS] == [PLUG_A, PLUG_C]
    assert entry.options[NAME] == PORCH


async def test_renaming_keeps_the_entity_id(hass: HomeAssistant):
    await add_fake_plugs(hass, PLUG_A)
    entry = await create_switch(hass, PORCH, [PLUG_A])
    result = await open_section(hass, entry, "basics")
    await hass.config_entries.options.async_configure(result["flow_id"], {NAME: "Front Porch"})
    await hass.async_block_till_done()
    assert entry.title == "Front Porch"
    assert hass.states.get("switch.porch_lights") is not None


async def test_in_service_switch_cannot_take_a_plug_another_in_service_switch_uses(hass: HomeAssistant):
    await add_fake_plugs(hass, PLUG_A, PLUG_B)
    await create_switch(hass, PORCH, [PLUG_A])
    tree = await create_switch(hass, TREE, [PLUG_B])
    result = await open_section(hass, tree, "plugs")
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {PLUGS: [PLUG_A], SHOWS_ON_WHEN: SHOWS_ON_WHEN_ANY_PLUG_IS_ON}
    )
    assert result["errors"] == {PLUGS: "plug_is_in_service_elsewhere"}
    assert result["description_placeholders"] == {"plug": PLUG_A, "other_switch": PORCH, "this_switch": TREE}


async def test_out_of_service_switch_can_add_a_plug_another_switch_uses(hass: HomeAssistant):
    await add_fake_plugs(hass, PLUG_A, PLUG_B)
    await create_switch(hass, PORCH, [PLUG_A])
    tree = await create_switch(hass, TREE, [PLUG_B])
    tree.runtime_data.set_in_service(False)
    result = await open_section(hass, tree, "plugs")
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {PLUGS: [PLUG_A, PLUG_B], SHOWS_ON_WHEN: SHOWS_ON_WHEN_ANY_PLUG_IS_ON}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY


async def test_cannot_rename_to_another_switchs_name(hass: HomeAssistant):
    await add_fake_plugs(hass, PLUG_A, PLUG_B)
    await create_switch(hass, PORCH, [PLUG_A])
    tree = await create_switch(hass, TREE, [PLUG_B])
    result = await open_section(hass, tree, "basics")
    result = await hass.config_entries.options.async_configure(result["flow_id"], {NAME: PORCH})
    assert result["errors"] == {NAME: "name_is_taken"}
