"""End-to-end tests: suggesting when something counts as running, from what Home Assistant's
recorder has kept."""

from datetime import timedelta

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util
from pytest_homeassistant.components.recorder.common import async_wait_recording_done

from custom_components.roleplug.panel_api import SUGGEST_RUNNING
from custom_components.roleplug.running_suggestion import (
    NO_CLEAR_GAP,
    NOT_ENOUGH_HISTORY,
)

from .roleplug_setup import install_roleplug
from .test_panel import ask, start_web_server

SENSOR, OTHER_SENSOR = "sensor.plug_a_power", "sensor.plug_b_power"
RUNS = 12


async def ask_for_a_suggestion(hass: HomeAssistant, hass_ws_client, sensors=(SENSOR,), **fields) -> dict:
    reply = await ask(hass, hass_ws_client, SUGGEST_RUNNING, power_sensors=list(sensors), **fields)
    assert reply["success"], reply
    return reply["result"]


async def keep_history(hass: HomeAssistant, sensor: str, idle: str, working: str) -> None:
    """Every four hours it works for 20 minutes, the last time four hours ago."""
    for run in range(RUNS, 0, -1):
        start = dt_util.utcnow() - timedelta(hours=4 * run)
        hass.states.async_set(sensor, idle, timestamp=(start - timedelta(hours=1)).timestamp())
        hass.states.async_set(sensor, working, timestamp=start.timestamp())
        hass.states.async_set(sensor, idle, timestamp=(start + timedelta(minutes=20)).timestamp())
    await async_wait_recording_done(hass)


@pytest.fixture
async def roleplug(recorder_mock, hass: HomeAssistant):
    await start_web_server(hass)
    await install_roleplug(hass)


async def test_the_suggestion_comes_from_the_recorded_power(roleplug, hass: HomeAssistant, hass_ws_client):
    await keep_history(hass, SENSOR, "3", "300")
    answer = await ask_for_a_suggestion(hass, hass_ws_client)
    assert answer["why_not"] is None
    found = answer["suggestion"]
    assert 3 < found["running_above_watts"] < 300
    assert (found["running_for_seconds"], found["stopped_for_seconds"]) == (5, 0)
    assert (found["idle_watts"], found["working_watts"]) == (3, 300)
    assert len(found["runs"]) == RUNS


async def test_only_the_days_asked_for_count(roleplug, hass: HomeAssistant, hass_ws_client):
    await keep_history(hass, SENSOR, "3", "300")
    found = (await ask_for_a_suggestion(hass, hass_ws_client, days=1))["suggestion"]
    assert len(found["runs"]) in (5, 6)


async def test_the_chosen_sensors_are_added_up(roleplug, hass: HomeAssistant, hass_ws_client):
    await keep_history(hass, SENSOR, "3", "300")
    await keep_history(hass, OTHER_SENSOR, "10", "10")
    found = (await ask_for_a_suggestion(hass, hass_ws_client, [SENSOR, OTHER_SENSOR, SENSOR]))["suggestion"]
    assert (found["idle_watts"], found["working_watts"]) == (13, 310)


async def test_it_says_why_there_is_no_suggestion(roleplug, hass: HomeAssistant, hass_ws_client):
    await keep_history(hass, OTHER_SENSOR, "10", "11")
    nothing = await ask_for_a_suggestion(hass, hass_ws_client)
    assert (nothing["suggestion"], nothing["why_not"]) == (None, NOT_ENOUGH_HISTORY)
    assert set(nothing["watts"]) == {None}
    always_the_same = await ask_for_a_suggestion(hass, hass_ws_client, [OTHER_SENSOR])
    assert (always_the_same["suggestion"], always_the_same["why_not"]) == (None, NO_CLEAR_GAP)
    assert max(watts for watts in always_the_same["watts"] if watts is not None) == 11, "the graph still shows it"


async def test_without_a_recorder_there_is_no_history(hass: HomeAssistant, hass_ws_client):
    await start_web_server(hass)
    await install_roleplug(hass)
    assert (await ask_for_a_suggestion(hass, hass_ws_client))["why_not"] == NOT_ENOUGH_HISTORY
