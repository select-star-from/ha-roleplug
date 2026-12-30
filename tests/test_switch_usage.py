"""Tests for switch_usage.py and node_red.py: where a virtual switch is used.

The switch's page lists the Home Assistant automations and scripts that use the
switch, and the ones that check its Automatic schedule toggle. Node-RED flows live
inside Node-RED where Home Assistant can't see them, so the page can only say
whether Node-RED is set up.
"""

import sys
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry
from homeassistant.setup import async_setup_component
from pytest_homeassistant.common import MockConfigEntry

from custom_components.roleplug.node_red import looks_like_node_red, node_red_is_set_up
from custom_components.roleplug.settings_keys import SCHEDULE_SWITCH
from custom_components.roleplug.switch_usage import (
    automations_and_scripts_using,
    checking_and_ignoring,
    switching_and_watching,
)

from .fake_plugs import PLUG_A, add_fake_plugs
from .plug_devices import register_plug_with_sensors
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


ADD_ON_MANAGER = "homeassistant.components.hassio"


@pytest.fixture
def add_on_list(hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch) -> Mock:
    """Home Assistant OS's list of add-ons. A stand-in: the real one needs packages only Home Assistant OS has."""
    get_addons_list = Mock()
    monkeypatch.setitem(sys.modules, ADD_ON_MANAGER, SimpleNamespace(get_addons_list=get_addons_list))
    hass.config.components.add("hassio")
    return get_addons_list


async def test_node_red_is_noticed_among_the_add_ons(hass: HomeAssistant, add_on_list: Mock):
    add_on_list.return_value = [{"slug": "core_mosquitto", "name": "Mosquitto broker"}]
    assert not node_red_is_set_up(hass)
    add_on_list.return_value = [{"slug": "a0d7b954_nodered", "name": "Node-RED"}]
    assert node_red_is_set_up(hass)


async def test_an_add_on_list_that_is_not_ready_counts_as_no_node_red(hass: HomeAssistant, add_on_list: Mock):
    """Just after a start. It only decides which explanation is shown, so it mustn't break the page."""
    add_on_list.side_effect = HomeAssistantError
    assert not node_red_is_set_up(hass)


async def test_without_the_add_on_packages_there_is_no_node_red(hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setitem(sys.modules, ADD_ON_MANAGER, None)  # what makes an import fail
    hass.config.components.add("hassio")
    assert not node_red_is_set_up(hass)


async def test_a_plug_picked_as_a_device_counts_too(hass: HomeAssistant):
    """In the editor. Its settings then hold the plug's registry id instead of its entity id."""
    plug, power_sensor, _ = register_plug_with_sensors(hass, "plug_a")
    registry = entity_registry.async_get(hass)
    device_id = registry.async_get(plug).device_id

    def by_device(alias: str, entity_id: str) -> dict:
        action = {"device_id": device_id, "domain": "switch", "type": "turn_on", "entity_id": registry.async_get(entity_id).id}
        return {"id": alias, "alias": alias, "triggers": [{"trigger": "event", "event_type": DUSK}], "actions": [action]}

    automations = [by_device("Picks the plug", plug), by_device("Picks its sensor", power_sensor)]
    assert await async_setup_component(hass, "automation", {"automation": automations})
    await hass.async_block_till_done()
    assert [each["name"] for each in switching_and_watching(hass, plug)[0]] == ["Picks the plug"]


async def test_a_blueprint_counts_by_what_it_does_with_the_plug(hass: HomeAssistant, tmp_path):
    await add_fake_plugs(hass, PLUG_A)
    blueprints = tmp_path / "blueprints" / "automation"
    blueprints.mkdir(parents=True)
    (blueprints / "follow.yaml").write_text(
        """
blueprint:
  name: Follow
  domain: automation
  input:
    watched: {}
    switched: {}
triggers:
  - trigger: state
    entity_id: !input watched
actions:
  - action: switch.turn_on
    target:
      entity_id: !input switched
"""
    )
    hass.config.config_dir = str(tmp_path)

    def follow(name: str, watched: str, switched: str) -> dict:
        return {"id": name, "alias": name, "use_blueprint": {"path": "follow.yaml", "input": {"watched": watched, "switched": switched}}}

    automations = [follow("Watches it", PLUG_A, "switch.fan"), follow("Switches it", "switch.fan", PLUG_A)]
    assert await async_setup_component(hass, "automation", {"automation": automations})
    await hass.async_block_till_done()
    switching, watching = switching_and_watching(hass, PLUG_A)
    assert [each["name"] for each in switching] == ["Switches it"]
    assert [each["name"] for each in watching] == ["Watches it"]


async def test_those_that_switch_it_without_checking_the_schedule_are_listed_apart(hass: HomeAssistant):
    await add_fake_plugs(hass, PLUG_A)
    await create_switch(hass, PORCH, [PLUG_A], **{SCHEDULE_SWITCH: True})

    def automation(alias: str, actions: list, conditions: list | None = None) -> dict:
        return {"id": alias, "alias": alias, "triggers": [{"trigger": "event", "event_type": DUSK}],
                "conditions": conditions or [], "actions": actions}

    def turn_off(entity_id: str) -> dict:
        return {"action": "switch.turn_off", "target": {"entity_id": entity_id}}

    automations = [
        AT_DUSK,
        automation("Checks in a template", [turn_off(PORCH_SWITCH)], [f"{{{{ is_state('{PORCH_SCHEDULE}', 'on') }}}}"]),
        automation("Off when we leave", [turn_off(PORCH_SWITCH), turn_off(PORCH_SCHEDULE)]),
        automation("Only pauses it", [turn_off(PORCH_SCHEDULE)]),
        automation("Only reads the switch", [{"event": "test_told"}], [{"condition": "state", "entity_id": PORCH_SWITCH, "state": "on"}]),
        UNRELATED,
    ]
    assert await async_setup_component(hass, "automation", {"automation": automations})
    assert await async_setup_component(hass, "script", {"script": GOODNIGHT_SCRIPT})
    await hass.async_block_till_done()
    checking, ignoring = checking_and_ignoring(hass, PORCH_SWITCH, PORCH_SCHEDULE)
    assert [each["name"] for each in checking] == ["Checks in a template", "Porch lights at dusk"]
    assert [each["name"] for each in ignoring] == ["Off when we leave", "Goodnight"]
