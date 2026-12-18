"""End-to-end tests: a whole virtual switch running in Home Assistant with fake plugs."""

from datetime import timedelta

import pytest

from homeassistant.const import STATE_OFF, STATE_ON, STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant, State
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
    mock_restore_cache,
    mock_restore_cache_with_extra_data,
)
from homeassistant.util import dt as dt_util

from custom_components.virtual_switches.settings_keys import (
    DEFAULT_SETTINGS,
    DOMAIN,
    NAME,
    PLUGS,
    POWER_MONITORING,
    POWER_SENSOR,
    RUNNING_ABOVE_WATTS,
    RUNNING_FOR_SECONDS,
    SCHEDULE_SWITCH,
    SHOW_AS,
    SHOW_AS_SWITCH,
    SHOWS_ON_WHEN,
    SHOWS_ON_WHEN_ALL_PLUGS_ARE_ON,
)

from .fake_plugs import (
    LIGHT_PLUG,
    PLUG_A,
    PLUG_B,
    PLUG_C,
    OTHER_POWER_SENSOR,
    POWER_SENSOR as FAKE_POWER_SENSOR,
    add_fake_plugs,
    set_plug,
    set_power,
    unplug,
)

NAME_OF_SWITCH = "Porch Lights"
THE_SWITCH = "switch.porch_lights"
IN_USE_THIS_SEASON = "switch.porch_lights_in_use_this_season"
AUTOMATIC_SCHEDULE = "switch.porch_lights_automatic_schedule"
RUNNING = "binary_sensor.porch_lights_running"
POWER = "sensor.porch_lights_power"
ENERGY = "sensor.porch_lights_energy"

RUNNING_ABOVE = 20
RUNNING_FOR = 5
STANDBY_WATTS = 2
RUNNING_WATTS = 300
JUST_OVER_THE_DELAY = timedelta(seconds=RUNNING_FOR + 1)
ONE_HOUR = timedelta(hours=1)
ONE_KILOWATT = 1000
ONE_KILOWATT_HOUR = 1.0
SAVED_KILOWATT_HOURS = 12.5
KILOWATT_HOURS = "kWh"


async def create_switch(hass: HomeAssistant, plugs: list[str], **settings) -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=DOMAIN,
        title=NAME_OF_SWITCH,
        data={SHOW_AS: SHOW_AS_SWITCH},
        options={**DEFAULT_SETTINGS, NAME: NAME_OF_SWITCH, PLUGS: plugs, **settings},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def press(hass: HomeAssistant, service: str, entity_id: str = THE_SWITCH) -> None:
    await hass.services.async_call("switch", service, {"entity_id": entity_id}, blocking=True)
    await hass.async_block_till_done()


def state_of(hass: HomeAssistant, entity_id: str) -> str:
    return hass.states.get(entity_id).state


async def test_turning_the_virtual_switch_on_turns_every_plug_on(hass: HomeAssistant):
    await add_fake_plugs(hass, PLUG_A, PLUG_B)
    await create_switch(hass, [PLUG_A, PLUG_B])
    await press(hass, "turn_on")
    assert state_of(hass, PLUG_A) == STATE_ON
    assert state_of(hass, PLUG_B) == STATE_ON
    assert state_of(hass, THE_SWITCH) == STATE_ON


async def test_pressing_a_plug_itself_updates_the_virtual_switch(hass: HomeAssistant):
    await add_fake_plugs(hass, PLUG_A, PLUG_B)
    await create_switch(hass, [PLUG_A, PLUG_B])
    await set_plug(hass, PLUG_A, STATE_ON)
    assert state_of(hass, THE_SWITCH) == STATE_ON


async def test_all_policy_needs_every_plug_on(hass: HomeAssistant):
    await add_fake_plugs(hass, PLUG_A, PLUG_B)
    await create_switch(hass, [PLUG_A, PLUG_B], **{SHOWS_ON_WHEN: SHOWS_ON_WHEN_ALL_PLUGS_ARE_ON})
    await set_plug(hass, PLUG_A, STATE_ON)
    assert state_of(hass, THE_SWITCH) == STATE_OFF


async def test_unplugged_plug_is_skipped_and_the_rest_still_switch(hass: HomeAssistant):
    switched_log = await add_fake_plugs(hass, PLUG_A, PLUG_B)
    await create_switch(hass, [PLUG_A, PLUG_B])
    await unplug(hass, PLUG_B)
    await press(hass, "turn_on")
    assert state_of(hass, THE_SWITCH) == STATE_ON
    assert switched_log == [("turn_on", PLUG_A)]


async def test_every_plug_unplugged_makes_the_switch_unavailable(hass: HomeAssistant):
    await add_fake_plugs(hass, PLUG_A)
    await create_switch(hass, [PLUG_A])
    await unplug(hass, PLUG_A)
    assert state_of(hass, THE_SWITCH) == STATE_UNAVAILABLE


async def test_light_plug_is_switched_with_the_light_service(hass: HomeAssistant):
    switched_log = await add_fake_plugs(hass, PLUG_A, LIGHT_PLUG)
    await create_switch(hass, [PLUG_A, LIGHT_PLUG])
    await press(hass, "turn_on")
    assert sorted(switched_log) == [("turn_on", LIGHT_PLUG), ("turn_on", PLUG_A)]
    assert state_of(hass, LIGHT_PLUG) == STATE_ON


async def test_out_of_season_switch_is_unavailable_not_deleted(hass: HomeAssistant):
    await add_fake_plugs(hass, PLUG_A)
    await create_switch(hass, [PLUG_A])
    await press(hass, "turn_off", IN_USE_THIS_SEASON)
    assert state_of(hass, THE_SWITCH) == STATE_UNAVAILABLE
    await press(hass, "turn_on", IN_USE_THIS_SEASON)
    assert state_of(hass, THE_SWITCH) == STATE_OFF


async def test_out_of_season_switch_does_not_switch_its_plugs(hass: HomeAssistant):
    """A schedule calling it while it's packed away does no harm."""
    switched_log = await add_fake_plugs(hass, PLUG_A)
    await create_switch(hass, [PLUG_A])
    await press(hass, "turn_off", IN_USE_THIS_SEASON)
    await press(hass, "turn_on")
    assert switched_log == []
    assert state_of(hass, PLUG_A) == STATE_OFF


async def test_automatic_schedule_switch_only_exists_when_chosen(hass: HomeAssistant):
    await add_fake_plugs(hass, PLUG_A)
    await create_switch(hass, [PLUG_A])
    assert hass.states.get(AUTOMATIC_SCHEDULE) is None


async def test_automatic_schedule_switch_can_be_paused(hass: HomeAssistant):
    await add_fake_plugs(hass, PLUG_A)
    await create_switch(hass, [PLUG_A], **{SCHEDULE_SWITCH: True})
    assert state_of(hass, AUTOMATIC_SCHEDULE) == STATE_ON
    await press(hass, "turn_off", AUTOMATIC_SCHEDULE)
    assert state_of(hass, AUTOMATIC_SCHEDULE) == STATE_OFF


async def test_swapping_a_plug_keeps_the_entity_id(hass: HomeAssistant):
    await add_fake_plugs(hass, PLUG_A, PLUG_B, PLUG_C)
    entry = await create_switch(hass, [PLUG_A, PLUG_B])
    hass.config_entries.async_update_entry(entry, options={**entry.options, PLUGS: [PLUG_A, PLUG_C]})
    await hass.async_block_till_done()
    await set_plug(hass, PLUG_C, STATE_ON)
    assert state_of(hass, THE_SWITCH) == STATE_ON


async def test_running_needs_power_above_threshold_for_the_delay(hass: HomeAssistant, freezer):
    await add_fake_plugs(hass, PLUG_A)
    await set_power(hass, FAKE_POWER_SENSOR, STANDBY_WATTS)
    await create_switch(
        hass,
        [PLUG_A],
        **{
            POWER_MONITORING: True,
            POWER_SENSOR: FAKE_POWER_SENSOR,
            RUNNING_ABOVE_WATTS: RUNNING_ABOVE,
            RUNNING_FOR_SECONDS: RUNNING_FOR,
        },
    )
    assert state_of(hass, RUNNING) == STATE_OFF
    await set_power(hass, FAKE_POWER_SENSOR, RUNNING_WATTS)
    assert state_of(hass, RUNNING) == STATE_OFF
    assert float(state_of(hass, POWER)) == RUNNING_WATTS

    freezer.tick(JUST_OVER_THE_DELAY)
    async_fire_time_changed(hass, dt_util.utcnow())
    await hass.async_block_till_done()
    assert state_of(hass, RUNNING) == STATE_ON


async def test_turning_power_monitoring_off_removes_its_entities(hass: HomeAssistant):
    await add_fake_plugs(hass, PLUG_A)
    entry = await create_switch(
        hass, [PLUG_A], **{POWER_MONITORING: True, POWER_SENSOR: FAKE_POWER_SENSOR}
    )
    assert hass.states.get(ENERGY) is not None
    hass.config_entries.async_update_entry(entry, options={**entry.options, POWER_MONITORING: False})
    await hass.async_block_till_done()
    assert hass.states.get(ENERGY) is None
    assert hass.states.get(THE_SWITCH) is not None


async def test_automatic_schedule_switch_keeps_its_state_after_restart(hass: HomeAssistant):
    """Restarting Home Assistant must not quietly re-enable a paused schedule or a packed-away switch."""
    mock_restore_cache(hass, [State(AUTOMATIC_SCHEDULE, STATE_OFF), State(IN_USE_THIS_SEASON, STATE_OFF)])
    await add_fake_plugs(hass, PLUG_A)
    await create_switch(hass, [PLUG_A], **{SCHEDULE_SWITCH: True})
    assert state_of(hass, AUTOMATIC_SCHEDULE) == STATE_OFF
    assert state_of(hass, IN_USE_THIS_SEASON) == STATE_OFF
    assert state_of(hass, THE_SWITCH) == STATE_UNAVAILABLE


async def test_energy_total_carries_on_after_restart(hass: HomeAssistant):
    mock_restore_cache_with_extra_data(
        hass,
        [(State(ENERGY, str(SAVED_KILOWATT_HOURS)), {"native_value": SAVED_KILOWATT_HOURS, "native_unit_of_measurement": KILOWATT_HOURS})],
    )
    await add_fake_plugs(hass, PLUG_A)
    await create_switch(hass, [PLUG_A], **{POWER_MONITORING: True, POWER_SENSOR: FAKE_POWER_SENSOR})
    assert float(state_of(hass, ENERGY)) == SAVED_KILOWATT_HOURS


async def test_energy_carries_over_after_plug_swap(hass: HomeAssistant, freezer):
    await add_fake_plugs(hass, PLUG_A, PLUG_C)
    await set_power(hass, FAKE_POWER_SENSOR, ONE_KILOWATT)
    entry = await create_switch(hass, [PLUG_A], **{POWER_MONITORING: True, POWER_SENSOR: FAKE_POWER_SENSOR})
    freezer.tick(ONE_HOUR)
    await set_power(hass, FAKE_POWER_SENSOR, 0)
    assert float(state_of(hass, ENERGY)) == pytest.approx(ONE_KILOWATT_HOUR)

    hass.config_entries.async_update_entry(
        entry, options={**entry.options, PLUGS: [PLUG_C], POWER_SENSOR: OTHER_POWER_SENSOR}
    )
    await hass.async_block_till_done()
    assert float(state_of(hass, ENERGY)) == pytest.approx(ONE_KILOWATT_HOUR)
