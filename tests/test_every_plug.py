"""End-to-end tests: every plug behind a virtual switch, as its page lists them.
Christmas holds Outdoor, which holds Tree (plug A) and Porch (plug B)."""

from homeassistant.core import HomeAssistant

from custom_components.roleplug.panel_api import SWITCH_DETAILS
from custom_components.roleplug.settings_keys import VIRTUAL_SWITCHES

from .fake_plugs import TURN_OFF, add_fake_plugs
from .roleplug_setup import change_switch, create_switch
from .test_groups_as_plugs import GROUP, add_group, press
from .test_panel import ask, start_web_server

PLUG_A, PLUG_B, PLUG_C = "switch.plug_a", "switch.plug_b", "switch.plug_c"


async def christmas(hass: HomeAssistant, plugs: list[str]) -> dict[str, str]:
    """Returns the ids of the switches by name."""
    await start_web_server(hass)
    await add_fake_plugs(hass, PLUG_A, PLUG_B, PLUG_C)
    tree = await create_switch(hass, "Tree", [PLUG_A])
    porch = await create_switch(hass, "Porch", [PLUG_B])
    outdoor = await create_switch(hass, "Outdoor", [], **{VIRTUAL_SWITCHES: [tree, porch]})
    top = await create_switch(hass, "Christmas", plugs, **{VIRTUAL_SWITCHES: [outdoor]})
    return {"Tree": tree, "Porch": porch, "Outdoor": outdoor, "Christmas": top}


async def details_of(hass: HomeAssistant, hass_ws_client, switch_id: str) -> dict:
    return (await ask(hass, hass_ws_client, SWITCH_DETAILS, switch_id=switch_id))["result"]


async def plugs_of(hass: HomeAssistant, hass_ws_client, switch_id: str) -> dict[str, tuple[list[str], bool]]:
    details = await details_of(hass, hass_ws_client, switch_id)
    return {plug["entity_id"]: (plug["through"], plug["in_service"]) for plug in details["every_plug"]}


async def test_every_plug_is_listed_with_the_way_to_it(hass: HomeAssistant, hass_ws_client):
    ids = await christmas(hass, [PLUG_C])
    assert await plugs_of(hass, hass_ws_client, ids["Christmas"]) == {
        PLUG_C: ([], True), PLUG_A: (["Outdoor", "Tree"], True), PLUG_B: (["Outdoor", "Porch"], True),
    }
    details = await details_of(hass, hass_ws_client, ids["Christmas"])
    assert details["in_service_inside"] == [f"switch.{name}_in_service" for name in ("outdoor", "tree", "porch")]


async def test_a_plug_behind_a_switch_out_of_service_is_still_listed(hass: HomeAssistant, hass_ws_client):
    ids = await christmas(hass, [])
    await press(hass, TURN_OFF, "switch.tree_in_service")
    assert await plugs_of(hass, hass_ws_client, ids["Christmas"]) == {
        PLUG_A: (["Outdoor", "Tree"], False), PLUG_B: (["Outdoor", "Porch"], True),
    }


async def test_the_way_that_is_in_service_is_the_one_shown(hass: HomeAssistant, hass_ws_client):
    """Tree is also in Downstairs; with Outdoor put away, that's the way it's switched."""
    ids = await christmas(hass, [])
    downstairs = await create_switch(hass, "Downstairs", [], **{VIRTUAL_SWITCHES: [ids["Tree"]]})
    await change_switch(hass, ids["Christmas"], **{VIRTUAL_SWITCHES: [ids["Outdoor"], downstairs]})
    await press(hass, TURN_OFF, "switch.outdoor_in_service")
    assert await plugs_of(hass, hass_ws_client, ids["Christmas"]) == {
        PLUG_A: (["Downstairs", "Tree"], True), PLUG_B: (["Outdoor", "Porch"], False),
    }


async def test_a_home_assistant_group_on_the_way_is_named(hass: HomeAssistant, hass_ws_client):
    ids = await christmas(hass, [])
    await add_group(hass, GROUP, [PLUG_C])
    await change_switch(hass, ids["Tree"], plugs=[GROUP])
    through, _ = (await plugs_of(hass, hass_ws_client, ids["Christmas"]))[PLUG_C]
    assert through == ["Outdoor", "Tree", hass.states.get(GROUP).name]


async def test_a_loop_does_no_harm(hass: HomeAssistant, hass_ws_client):
    ids = await christmas(hass, [])
    await change_switch(hass, ids["Tree"], **{VIRTUAL_SWITCHES: [ids["Christmas"]]})
    assert set(await plugs_of(hass, hass_ws_client, ids["Christmas"])) == {PLUG_A, PLUG_B}
