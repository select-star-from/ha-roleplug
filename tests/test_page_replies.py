"""The page's tests (tests/page/) talk to a stand-in. This keeps the stand-in telling the truth.

tests/page/messages.json has every message the page's tests send. Here each one goes to the real
RolePlug, in that order, and what comes back must be what tests/page/replies.json says. The
stand-in answers from that file, and refuses a message that isn't in messages.json.

After a change to messages.json, or to what RolePlug answers on purpose, record the replies again:

    RECORD_REPLIES=1 pytest tests/test_page_replies.py
"""

import json
import os
from pathlib import Path

from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry, device_registry
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util

from custom_components.roleplug.panel_api import SUGGEST_RUNNING, TEXTS
from custom_components.roleplug.settings_keys import (
    AREA,
    ICON,
    IN_SERVICE_FROM,
    IN_SERVICE_UNTIL,
    POWER_SENSORS,
    RUNNING_ABOVE_WATTS,
    RUNNING_FOR_SECONDS,
    SCHEDULE_SWITCH,
    STOPPED_FOR_SECONDS,
    TRACK_ENERGY,
    TRACK_RUNNING,
    VIRTUAL_SWITCHES,
)

from .fake_plugs import set_power
from .plug_devices import register_plug_with_sensors
from .roleplug_setup import create_switch
from .test_panel import start_web_server

PAGE_TESTS = Path(__file__).parent / "page"
MESSAGES = PAGE_TESTS / "messages.json"
REPLIES = PAGE_TESTS / "replies.json"
RECORD = "RECORD_REPLIES"

PUMP, POND, GARDEN = "Pump", "Pond", "Garden"
NEW_SWITCH = "New"
PLUG_NAMES = {"plug_a": "Plug A", "plug_b": "Plug B", "plug_c": "Plug C"}
PUMP_WATTS = 40
COUNTED_FROM = "counted_from"
RECORDED_ON = "2026-06-15"  # stands in for today, so the recording is the same every day
# Nothing at its standard value, so a setting the page loses is noticed.
PUMP_SETTINGS = {
    ICON: "mdi:pump",
    TRACK_RUNNING: True,
    TRACK_ENERGY: True,
    RUNNING_ABOVE_WATTS: 35,
    RUNNING_FOR_SECONDS: 10,
    STOPPED_FOR_SECONDS: 180,
    SCHEDULE_SWITCH: True,
    IN_SERVICE_FROM: "01-01",  # all year, so it doesn't matter when the test runs
    IN_SERVICE_UNTIL: "12-31",
}
WATERING = {
    "id": "watering",
    "alias": "Water the garden",
    "triggers": [{"trigger": "event", "event_type": "test_watering"}],
    "actions": [{"action": "switch.turn_on", "target": {"entity_id": "switch.pump"}}],
}
NIGHT = "moving: Pump off at night uses plug A"
"""The message with that automation's settings, as the page gets them from Home Assistant's editor."""
WHEN_RECORDED = {"start": 1_700_000_000, "end": 1_700_864_000}
"""Instead of the last ten days, which are others every time."""
ATTRIBUTES_THE_PAGE_READS = ("friendly_name", "device_class", "unit_of_measurement", "supported_color_modes", "brightness", "plugs_on", "plugs_off", COUNTED_FROM)


async def set_up_the_house(hass: HomeAssistant) -> dict[str, str]:
    """Pump on plug A, Pond on plug B, both in Garden, and plug C free. An automation uses Pump.
    Returns {real id: the name for it in the files}."""
    await start_web_server(hass)
    plugs, sensors = [], []
    for plug_name, shown_as in PLUG_NAMES.items():
        plug, power_sensor, _ = register_plug_with_sensors(hass, plug_name)
        hass.states.async_set(plug, "on", {"friendly_name": shown_as})
        await set_power(hass, power_sensor, PUMP_WATTS)
        plugs.append(plug)
        sensors.append(power_sensor)
    backyard = area_registry.async_get(hass).async_create("Backyard")
    pump = await create_switch(
        hass, PUMP, [plugs[0]], **PUMP_SETTINGS, **{AREA: backyard.id, POWER_SENSORS: [sensors[0]]}
    )
    pond = await create_switch(hass, POND, [plugs[1]])
    garden = await create_switch(hass, GARDEN, [], **{VIRTUAL_SWITCHES: [pump, pond], TRACK_ENERGY: True, SCHEDULE_SWITCH: True})
    assert await async_setup_component(hass, "automation", {"automation": [WATERING, json.loads(MESSAGES.read_text(encoding="utf-8"))[NIGHT]["config"]]})
    await hass.async_block_till_done()
    devices = {device.id: f"device_of_{device.name}" for device in device_registry.async_get(hass).devices}
    return {pump: f"id_of_{PUMP}", pond: f"id_of_{POND}", garden: f"id_of_{GARDEN}", **devices}


def with_names(value, names: dict[str, str]):
    """The same, with every random id swapped for its name (or back, given the names the other way round)."""
    text = json.dumps(value)
    for each, instead in names.items():
        text = text.replace(f'"{each}"', f'"{instead}"')
    return json.loads(text)


def states_the_page_reads(hass: HomeAssistant) -> dict[str, dict]:
    today = dt_util.now().date().isoformat()
    return {
        state.entity_id: {
            "state": state.state,
            "attributes": {key: RECORDED_ON if state.attributes[key] == today else state.attributes[key] for key in ATTRIBUTES_THE_PAGE_READS if key in state.attributes},
        }
        for state in sorted(hass.states.async_all(), key=lambda state: state.entity_id)
    }


async def test_the_page_tests_use_what_roleplug_really_answers(hass: HomeAssistant, hass_ws_client):
    names = await set_up_the_house(hass)
    ids = {name: each for each, name in names.items()}
    client = await hass_ws_client(hass)
    recorded = {"states": states_the_page_reads(hass), "replies": {}}
    for number, (title, message) in enumerate(json.loads(MESSAGES.read_text(encoding="utf-8")).items(), start=1):
        await client.send_json({"id": number, **with_names(message, ids)})
        reply = await client.receive_json()
        assert reply["success"], f'RolePlug doesn\'t accept the message "{title}": {reply["error"]}'
        await hass.async_block_till_done()
        if message["type"] == TEXTS:
            continue  # the stand-in reads en.json itself, so a new wording doesn't need recording
        if "switch_id" in reply["result"]:
            names[reply["result"]["switch_id"]] = f"id_of_{NEW_SWITCH}"
        if message["type"] == SUGGEST_RUNNING:
            reply["result"].update(WHEN_RECORDED)
        recorded["replies"][title] = with_names(reply["result"], names)

    if os.environ.get(RECORD):
        REPLIES.write_text(json.dumps(recorded, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    assert recorded == json.loads(REPLIES.read_text(encoding="utf-8")), (
        "RolePlug answers the page differently from tests/page/replies.json. If that's on purpose, "
        f"record it again ({RECORD}=1 pytest {Path(__file__).name}) and run the page's tests (npm test)."
    )
