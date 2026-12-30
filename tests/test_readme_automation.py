"""The README's sump pump automation, run as written there: it notifies when it should, and only then."""

from datetime import timedelta
from pathlib import Path

import pytest
import yaml
from homeassistant.const import EVENT_HOMEASSISTANT_STARTED
from homeassistant.core import CoreState, HomeAssistant
from homeassistant.setup import async_setup_component
from pytest_homeassistant.common import async_fire_time_changed, async_mock_service

from .fake_plugs import PLUG_A, PLUG_B, TURN_OFF, add_fake_plugs, set_plug, unplug
from .roleplug_setup import change_switch, create_switch
from .test_groups_as_plugs import press

README = Path(__file__).parent.parent / "README.md"
FIRST_LINE = "alias: Sump pump is offline"
ON = "on"


def automation_in_the_readme() -> dict:
    [found] = [block for block in README.read_text().split("```yaml\n") if block.startswith(FIRST_LINE)]
    return yaml.safe_load(found.split("```")[0])


@pytest.fixture
async def notified(hass: HomeAssistant) -> list:
    await add_fake_plugs(hass, PLUG_A, PLUG_B)
    calls = async_mock_service(hass, "notify", "mobile_app_your_phone")
    assert await async_setup_component(hass, "automation", {"automation": [automation_in_the_readme()]})
    return calls


@pytest.fixture
def pass_minutes(hass: HomeAssistant, freezer):
    async def pass_minutes(minutes: float) -> None:
        freezer.tick(timedelta(minutes=minutes, seconds=1))
        async_fire_time_changed(hass)
        await hass.async_block_till_done()

    return pass_minutes


async def test_notifies_once_after_five_minutes_offline(hass: HomeAssistant, notified, pass_minutes):
    await create_switch(hass, "Sump Pump", [PLUG_A])
    await unplug(hass, PLUG_A)
    await pass_minutes(4)
    assert not notified
    await pass_minutes(1)
    assert [call.data["title"] for call in notified] == ["Sump pump is offline"]
    await pass_minutes(60)
    assert len(notified) == 1


async def test_says_nothing_about_a_short_dropout_or_out_of_service(hass: HomeAssistant, notified, pass_minutes):
    await create_switch(hass, "Sump Pump", [PLUG_A])
    await unplug(hass, PLUG_A)
    await pass_minutes(3)
    await set_plug(hass, PLUG_A, ON)
    await pass_minutes(10)
    await press(hass, TURN_OFF, "switch.sump_pump_in_service")
    await pass_minutes(10)
    assert not notified


async def test_still_works_after_swapping_the_plug(hass: HomeAssistant, notified, pass_minutes):
    pump = await create_switch(hass, "Sump Pump", [PLUG_A])
    await change_switch(hass, pump, plugs=[PLUG_B])
    await unplug(hass, PLUG_A)
    await pass_minutes(10)
    assert not notified
    await unplug(hass, PLUG_B)
    await pass_minutes(5)
    assert len(notified) == 1


async def test_tells_again_when_home_assistant_restarts_with_the_plug_offline(hass: HomeAssistant, notified, pass_minutes):
    """Automations only listen once Home Assistant has started, so the sensor may not turn on before that."""
    hass.set_state(CoreState.starting)
    await unplug(hass, PLUG_A)
    await create_switch(hass, "Sump Pump", [PLUG_A])
    assert hass.states.get("binary_sensor.sump_pump_plug_offline").state == "unknown"
    hass.set_state(CoreState.running)
    hass.bus.async_fire(EVENT_HOMEASSISTANT_STARTED)
    await hass.async_block_till_done()
    assert hass.states.get("binary_sensor.sump_pump_plug_offline").state == ON
    await pass_minutes(5)
    assert len(notified) == 1


async def test_tells_again_after_a_change_to_the_switch_if_it_is_still_offline(hass: HomeAssistant, notified, pass_minutes):
    pump = await create_switch(hass, "Sump Pump", [PLUG_A])
    await unplug(hass, PLUG_A)
    await pass_minutes(5)
    await change_switch(hass, pump, icon="mdi:pump")  # restarts RolePlug
    await pass_minutes(5)
    assert len(notified) == 2


async def test_the_sensor_names_any_plug_that_is_offline(hass: HomeAssistant, notified):
    await create_switch(hass, "Sump Pump", [PLUG_A, PLUG_B])
    sensor = "binary_sensor.sump_pump_plug_offline"
    assert hass.states.get(sensor).state == "off"
    await unplug(hass, PLUG_B)
    assert hass.states.get(sensor).state == ON
    assert hass.states.get(sensor).attributes["plugs_offline"] == [PLUG_B]
    await press(hass, TURN_OFF, "switch.sump_pump_in_service")
    assert hass.states.get(sensor).state == "off"
