"""End-to-end tests: an automation is changed and put back through Home Assistant's own editor, the way the page does it."""

import json

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry
from homeassistant.setup import async_setup_component

from custom_components.roleplug.moved_automations import (
    MovedAutomations,
    moved_automations,
)
from custom_components.roleplug.panel_api import (
    ADD_SCHEDULE_CHECK,
    FORGET_MOVE,
    MOVE_AUTOMATION,
    MOVED_AUTOMATIONS,
    REMEMBER_MOVE,
)
from custom_components.roleplug.settings_keys import (
    SCHEDULE_SWITCH,
    SHOW_AS,
    SHOW_AS_LIGHT,
)
from custom_components.roleplug.switch_usage import (
    checking_and_ignoring,
    switching_and_watching,
)

from .fake_plugs import DIMMER, PLUG_A, PLUG_B, add_fake_dimmers, add_fake_plugs
from .roleplug_setup import create_switch, roleplug_entry
from .test_panel import ask, start_web_server

PORCH = "switch.porch"
GARDEN, GARDEN_SCHEDULE = "switch.garden", "switch.garden_automatic_schedule"
DUSK = {"kind": "automation", "config_id": "dusk"}
IN_THE_FILES = {
    "configuration.yaml": "automation: !include automations.yaml\nscript: !include scripts.yaml\n",
    "automations.yaml": f"""
- id: dusk
  alias: Dusk
  description: ''
  triggers:
  - trigger: state
    entity_id: {PLUG_A}
    to: 'on'
  conditions: []
  actions:
  - action: switch.turn_on
    metadata: {{}}
    data: {{}}
    target:
      entity_id: {PLUG_A}
  - delay: '00:05:00'
  mode: single
- id: other
  alias: Other
  triggers: []
  actions: []
""",
    "scripts.yaml": f"""
goodnight:
  alias: Goodnight
  sequence:
  - action: switch.turn_off
    target:
      entity_id: [{PLUG_A}]
""",
}


async def answer_to(hass: HomeAssistant, hass_ws_client, command: str, **fields) -> dict:
    reply = await ask(hass, hass_ws_client, command, **fields)
    assert reply["success"], reply
    return reply["result"]


@pytest.fixture
async def editor(hass: HomeAssistant, hass_client, tmp_path):
    """Home Assistant's own editor, on real files. Porch is on plug A."""
    for name, text in IN_THE_FILES.items():
        (tmp_path / name).write_text(text)
    hass.config.config_dir = str(tmp_path)
    await start_web_server(hass)
    await add_fake_plugs(hass, PLUG_A, PLUG_B)
    porch = await create_switch(hass, "Porch", [PLUG_A])
    for part in ("automation", "script"):
        assert await async_setup_component(hass, part, {})
        await hass.services.async_call(part, "reload", blocking=True)
    assert await async_setup_component(hass, "config", {})
    client = await hass_client()

    async def editor(kind: str, config_id: str, settings: dict | None = None) -> dict:
        address = f"/api/config/{kind}/config/{config_id}"
        reply = await (client.get(address) if settings is None else client.post(address, json=settings))
        await hass.async_block_till_done()
        assert reply.status == 200, await reply.text()
        return await reply.json()

    editor.porch = porch
    return editor


@pytest.mark.parametrize(("kind", "config_id"), [("automation", "dusk"), ("script", "goodnight")])
async def test_change_it_and_put_it_back(hass: HomeAssistant, hass_ws_client, editor, kind, config_id):
    before = await editor(kind, config_id)
    found = await answer_to(hass, hass_ws_client, MOVE_AUTOMATION, switch_id=editor.porch, config=before)
    await answer_to(hass, hass_ws_client, REMEMBER_MOVE, kind=kind, config_id=config_id, name="It", switch_name="Porch", before=before, after=found["config"])
    await editor(kind, config_id, found["config"])
    assert kind not in [each["kind"] for each in switching_and_watching(hass, PLUG_A)[0]]
    assert kind in [each["kind"] for each in switching_and_watching(hass, PORCH)[0]]

    [record] = (await answer_to(hass, hass_ws_client, MOVED_AUTOMATIONS))["moved"]
    assert await editor(kind, config_id) == record["after"], "or Undo would think someone changed it"
    await editor(kind, config_id, record["before"])
    assert await editor(kind, config_id) == before
    assert kind in [each["kind"] for each in switching_and_watching(hass, PLUG_A)[0]]
    await answer_to(hass, hass_ws_client, FORGET_MOVE, kind=kind, config_id=config_id)
    assert (await answer_to(hass, hass_ws_client, MOVED_AUTOMATIONS))["moved"] == []


async def test_the_other_automations_in_the_file_stay_as_they_are(hass: HomeAssistant, editor):
    other = await editor("automation", "other")
    await editor("automation", "dusk", {**await editor("automation", "dusk"), "alias": "Dusk 2"})
    assert await editor("automation", "other") == other


async def test_changed_twice_goes_back_to_the_first(hass: HomeAssistant, editor):
    moved = moved_automations(hass)
    await moved.remember(**DUSK, name="Dusk", switch="Porch", before={"v": 1}, after={"v": 2})
    await moved.remember(**DUSK, name="Dusk", switch="Garden", before={"v": 2}, after={"v": 3})
    [record] = moved.everything()
    assert (record["before"], record["after"], record["switches"]) == ({"v": 1}, {"v": 3}, ["Porch", "Garden"])
    await moved.was_not_saved(**DUSK)
    [record] = moved.everything()
    assert (record["before"], record["after"], record["switches"]) == ({"v": 1}, {"v": 2}, ["Porch"])
    await moved.was_not_saved(**DUSK)
    assert moved.everything() == []


async def test_someone_elses_edit_in_between_is_not_undone(hass: HomeAssistant, editor):
    moved = moved_automations(hass)
    await moved.remember(**DUSK, name="Dusk", switch="Porch", before={"v": 1}, after={"v": 2})
    await moved.remember(**DUSK, name="Dusk", switch="Garden", before={"v": "edited"}, after={"v": 3})
    [record] = moved.everything()
    assert (record["before"], record["switches"]) == ({"v": "edited"}, ["Garden"])


async def test_undo_survives_a_restart_but_not_removing_roleplug(hass: HomeAssistant, editor, hass_storage):
    await moved_automations(hass).remember(**DUSK, name="Dusk", switch="Porch", before={"v": 1}, after={"v": 2})
    after_restart = MovedAutomations(hass)
    await after_restart.load()
    assert after_restart.everything() == moved_automations(hass).everything() != []
    await hass.config_entries.async_remove(roleplug_entry(hass).entry_id)
    assert moved_automations(hass).everything() == []
    assert "roleplug.moved_automations" not in hass_storage


async def test_a_brightness_goes_along_only_if_the_virtual_switch_can_dim(hass: HomeAssistant, hass_ws_client):
    await start_web_server(hass)
    await add_fake_dimmers(hass, DIMMER)
    dimmed = {"action": "light.turn_on", "target": {"entity_id": DIMMER}, "data": {"brightness_pct": 40}}
    lamp = await create_switch(hass, "Lamp", [DIMMER], **{SHOW_AS: SHOW_AS_LIGHT})
    found = await answer_to(hass, hass_ws_client, MOVE_AUTOMATION, switch_id=lamp, config={"actions": [dimmed]})
    assert found["config"] == {"actions": [{**dimmed, "target": {"entity_id": "light.lamp"}}]}
    assert found["moves"][0]["settings"] == {"brightness_pct": 40}
    plain = await create_switch(hass, "Plain", [DIMMER])
    found = await answer_to(hass, hass_ws_client, MOVE_AUTOMATION, switch_id=plain, config={"actions": [dimmed]})
    assert (found["moves"], found["still_used_in"]) == ([], ["action"])


@pytest.mark.parametrize(("kind", "config_id"), [("automation", "dusk"), ("script", "goodnight")])
async def test_add_the_schedule_check_and_undo_it(hass: HomeAssistant, hass_ws_client, editor, kind, config_id):
    garden = await create_switch(hass, "Garden", [PLUG_B], **{SCHEDULE_SWITCH: True})
    before = await editor(kind, config_id)
    await editor(kind, config_id, json.loads(json.dumps(before).replace(PLUG_A, GARDEN)))
    before = await editor(kind, config_id)
    assert [each["kind"] for each in checking_and_ignoring(hass, GARDEN, GARDEN_SCHEDULE)[1]] == [kind]

    found = await answer_to(hass, hass_ws_client, ADD_SCHEDULE_CHECK, switch_id=garden, config=before)
    assert found["waits"]
    await answer_to(hass, hass_ws_client, REMEMBER_MOVE, kind=kind, config_id=config_id, name="It", switch_name="Garden",
                    before=before, after=found["config"], added_check=True)
    await editor(kind, config_id, found["config"])
    checking, ignoring = checking_and_ignoring(hass, GARDEN, GARDEN_SCHEDULE)
    assert ([each["kind"] for each in checking], ignoring) == ([kind], [])

    [record] = (await answer_to(hass, hass_ws_client, MOVED_AUTOMATIONS))["moved"]
    assert (record["switches"], record["schedules"]) == ([], ["Garden"])
    assert await editor(kind, config_id) == record["after"], "or Undo would think someone changed it"
    await editor(kind, config_id, record["before"])
    assert await editor(kind, config_id) == before


async def test_no_check_without_an_automatic_schedule(hass: HomeAssistant, hass_ws_client, editor):
    reply = await ask(hass, hass_ws_client, ADD_SCHEDULE_CHECK, switch_id=editor.porch, config={"actions": []})
    assert reply["error"]["code"] == "not_found"


async def test_a_record_from_before_the_schedule_check_still_works(hass: HomeAssistant, editor):
    moved = moved_automations(hass)
    moved.moved["automation/dusk"] = {**DUSK, "name": "Dusk", "switches": ["Porch"], "versions": [{"v": 1}, {"v": 2}]}
    await moved.remember(**DUSK, name="Dusk", switch="Porch", before={"v": 2}, after={"v": 3}, added_check=True)
    [record] = moved.everything()
    assert (record["before"], record["switches"], record["schedules"]) == ({"v": 1}, ["Porch"], ["Porch"])
    await moved.was_not_saved(**DUSK)
    [record] = moved.everything()
    assert (record["after"], record["switches"], record["schedules"]) == ({"v": 2}, ["Porch"], [])


async def test_what_else_would_be_skipped_goes_by_name(hass: HomeAssistant, hass_ws_client, editor):
    garden = await create_switch(hass, "Garden", [PLUG_B], **{SCHEDULE_SWITCH: True})
    hass.states.async_set("scene.evening", "unknown", {"friendly_name": "Evening lights off"})
    hass.states.async_set("switch.fan", "on", {"friendly_name": "Fan"})
    turn_on = {"action": "switch.turn_on", "target": {"entity_id": [GARDEN, "switch.fan"]}}
    actions = [turn_on, {"action": "notify.phone"}, {"scene": "scene.evening"}, turn_on]
    found = await answer_to(hass, hass_ws_client, ADD_SCHEDULE_CHECK, switch_id=garden, config={"actions": actions})
    assert found["also"] == [
        {"name": "Evening lights off", "is_phrase": True}, {"name": "Fan", "is_phrase": False}, {"name": "notify.phone", "is_phrase": False},
    ]


async def test_every_change_to_the_list_is_saved(hass: HomeAssistant, editor):
    async def after_a_restart() -> list[dict]:
        restarted = MovedAutomations(hass)
        await restarted.load()
        return restarted.everything()

    moved = moved_automations(hass)
    await moved.remember(**DUSK, name="Dusk", switch="Porch", before={"v": 1}, after={"v": 2})
    await moved.remember(**DUSK, name="Dusk", switch="Garden", before={"v": 2}, after={"v": 3})
    await moved.was_not_saved(**DUSK)
    assert [each["after"] for each in await after_a_restart()] == [{"v": 2}]
    await moved.forget(**DUSK)
    assert await after_a_restart() == []


async def test_a_switch_deleted_since_says_so(hass: HomeAssistant, hass_ws_client, editor):
    reply = await ask(hass, hass_ws_client, MOVE_AUTOMATION, switch_id="deleted", config={"actions": []})
    assert reply["error"]["code"] == "not_found"


async def test_something_picked_by_device_goes_by_name_too(hass: HomeAssistant, hass_ws_client, editor):
    garden = await create_switch(hass, "Garden", [PLUG_B], **{SCHEDULE_SWITCH: True})
    picked_by_device = entity_registry.async_get(hass).async_get(PLUG_A).id
    turn_on = {"action": "switch.turn_on", "target": {"entity_id": [GARDEN, picked_by_device]}}
    found = await answer_to(hass, hass_ws_client, ADD_SCHEDULE_CHECK, switch_id=garden, config={"actions": [turn_on, {"delay": 5}]})
    assert [each["name"] for each in found["also"]] == [hass.states.get(PLUG_A).name]
