"""Tests for switch_usage.py and node_red.py: where a virtual switch is used.

The switch's page lists the Home Assistant automations and scripts that use the
switch, and the ones that check its Automatic schedule toggle. Node-RED flows live
inside Node-RED where Home Assistant can't see them, so the page can only say
whether Node-RED is set up.
"""

from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.roleplug.node_red import looks_like_node_red, node_red_is_set_up
from custom_components.roleplug.settings_keys import SCHEDULE_SWITCH
from custom_components.roleplug.switch_usage import automations_and_scripts_using

from .fake_plugs import PLUG_A, add_fake_plugs
from .roleplug_setup import create_switch

PORCH = "Porch Lights"
PORCH_SWITCH = "switch.porch_lights"
PORCH_SCHEDULE = "switch.porch_lights_automatic_schedule"
DUSK = "test_dusk"
MORNING = "test_morning"
"""Made-up events to start the sample automations; a clock time would leave timers running."""
AT_DUSK = {
    "id": "porch_at_dusk",
    "alias": "Porch lights at dusk",
    "triggers": [{"trigger": "event", "event_type": DUSK}],
    "conditions": [{"condition": "state", "entity_id": PORCH_SCHEDULE, "state": "on"}],
    "actions": [{"action": "switch.turn_on", "target": {"entity_id": PORCH_SWITCH}}],
}
UNRELATED = {
    "id": "something_else",
    "alias": "Something else",
    "triggers": [{"trigger": "event", "event_type": MORNING}],
    "actions": [{"action": "switch.turn_on", "target": {"entity_id": PLUG_A}}],
}
GOODNIGHT_SCRIPT = {"goodnight": {"alias": "Goodnight", "sequence": [{"action": "switch.turn_off", "target": {"entity_id": PORCH_SWITCH}}]}}


async def set_up_porch_with_automations(hass: HomeAssistant) -> None:
    await add_fake_plugs(hass, PLUG_A)
    await create_switch(hass, PORCH, [PLUG_A], **{SCHEDULE_SWITCH: True})
    assert await async_setup_component(hass, "automation", {"automation": [AT_DUSK, UNRELATED]})
    assert await async_setup_component(hass, "script", {"script": GOODNIGHT_SCRIPT})
    await hass.async_block_till_done()


async def test_lists_the_automations_and_scripts_that_use_the_switch(hass: HomeAssistant):
    await set_up_porch_with_automations(hass)
    used_by = automations_and_scripts_using(hass, PORCH_SWITCH)
    assert {"entity_id": "automation.porch_lights_at_dusk", "name": "Porch lights at dusk",
            "kind": "automation", "edit_path": "/config/automation/edit/porch_at_dusk"} in used_by
    assert {"entity_id": "script.goodnight", "name": "Goodnight",
            "kind": "script", "edit_path": "/config/script/edit/goodnight"} in used_by
    assert "automation.something_else" not in [item["entity_id"] for item in used_by]


async def test_lists_the_automations_that_check_the_schedule(hass: HomeAssistant):
    await set_up_porch_with_automations(hass)
    checks = automations_and_scripts_using(hass, PORCH_SCHEDULE)
    assert [item["entity_id"] for item in checks] == ["automation.porch_lights_at_dusk"]


async def test_without_automations_set_up_nothing_is_listed(hass: HomeAssistant):
    assert automations_and_scripts_using(hass, PORCH_SWITCH) == []


async def test_node_red_is_noticed_through_its_companion_integration(hass: HomeAssistant):
    assert not node_red_is_set_up(hass)
    MockConfigEntry(domain="nodered").add_to_hass(hass)
    assert node_red_is_set_up(hass)


def test_the_node_red_add_on_is_recognised_by_its_name():
    assert looks_like_node_red("a0d7b954_nodered")
    assert looks_like_node_red("Node-RED")
    assert not looks_like_node_red("core_mosquitto")
