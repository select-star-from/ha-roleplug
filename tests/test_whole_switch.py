"""End-to-end tests: a whole virtual switch running in Home Assistant with fake plugs."""

from datetime import timedelta

import pytest
from homeassistant.const import STATE_OFF, STATE_ON, STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant, State
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import (
    async_fire_time_changed,
    mock_restore_cache,
    mock_restore_cache_with_extra_data,
)

from custom_components.roleplug.settings_keys import (
    PLUGS,
    POWER_SENSORS,
    RUNNING_ABOVE_WATTS,
    RUNNING_FOR_SECONDS,
    SCHEDULE_SWITCH,
    SHOW_AS,
    SHOW_AS_LIGHT,
    SHOWS_ON_WHEN,
    SHOWS_ON_WHEN_ALL_PLUGS_ARE_ON,
    STOPPED_FOR_SECONDS,
    TRACK_ENERGY,
    TRACK_RUNNING,
)

from .fake_plugs import (
    LIGHT_PLUG,
    OTHER_POWER_SENSOR,
    PLUG_A,
    PLUG_B,
    PLUG_C,
    add_fake_plugs,
    set_plug,
    set_power,
    unplug,
)
from .fake_plugs import POWER_SENSOR as FAKE_POWER_SENSOR
from .roleplug_setup import change_switch, running_switch
from .roleplug_setup import create_switch as save_switch

NAME_OF_SWITCH = "Porch Lights"
THE_SWITCH = "switch.porch_lights"
SHOWN_AS_A_LIGHT = "light.porch_lights"
IN_SERVICE = "switch.porch_lights_in_service"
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


async def create_switch(hass: HomeAssistant, plugs: list[str], **settings) -> str:
    return await save_switch(hass, NAME_OF_SWITCH, plugs, **settings)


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


async def test_a_switch_shown_as_a_light_turns_its_plugs_on_and_off(hass: HomeAssistant):
    switched_log = await add_fake_plugs(hass, PLUG_A)
    await create_switch(hass, [PLUG_A], **{SHOW_AS: SHOW_AS_LIGHT})
    for service, state in (("turn_on", STATE_ON), ("turn_off", STATE_OFF)):
        await hass.services.async_call("light", service, {"entity_id": SHOWN_AS_A_LIGHT}, blocking=True)
        await hass.async_block_till_done()
        assert state_of(hass, SHOWN_AS_A_LIGHT) == state
    assert switched_log == [("turn_on", PLUG_A), ("turn_off", PLUG_A)]


async def test_out_of_service_switch_is_unavailable_not_deleted(hass: HomeAssistant):
    await add_fake_plugs(hass, PLUG_A)
    await create_switch(hass, [PLUG_A])
    await press(hass, "turn_off", IN_SERVICE)
    assert state_of(hass, THE_SWITCH) == STATE_UNAVAILABLE
    await press(hass, "turn_on", IN_SERVICE)
    assert state_of(hass, THE_SWITCH) == STATE_OFF


async def test_out_of_service_switch_does_not_switch_its_plugs(hass: HomeAssistant):
    """A schedule calling it while it's packed away does no harm."""
    switched_log = await add_fake_plugs(hass, PLUG_A)
    await create_switch(hass, [PLUG_A])
    await press(hass, "turn_off", IN_SERVICE)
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
    switch_id = await create_switch(hass, [PLUG_A, PLUG_B])
    await change_switch(hass, switch_id, **{PLUGS: [PLUG_A, PLUG_C]})
    await set_plug(hass, PLUG_C, STATE_ON)
    assert state_of(hass, THE_SWITCH) == STATE_ON


async def test_running_needs_power_above_threshold_for_the_delay(hass: HomeAssistant, freezer):
    await add_fake_plugs(hass, PLUG_A)
    await set_power(hass, FAKE_POWER_SENSOR, STANDBY_WATTS)
    await create_switch(
        hass,
        [PLUG_A],
        **{
            TRACK_RUNNING: True,
            POWER_SENSORS: [FAKE_POWER_SENSOR],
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


STOPPED_FOR = 180


async def test_running_turns_off_by_itself_once_a_pause_lasts_too_long(hass: HomeAssistant, freezer):
    """The plug sends no reading at that moment: it already said the power is low."""

    async def wait(seconds: int) -> None:
        freezer.tick(timedelta(seconds=seconds))
        async_fire_time_changed(hass, dt_util.utcnow())
        await hass.async_block_till_done()

    await add_fake_plugs(hass, PLUG_A)
    await set_power(hass, FAKE_POWER_SENSOR, RUNNING_WATTS)
    await create_switch(
        hass, [PLUG_A],
        **{TRACK_RUNNING: True, POWER_SENSORS: [FAKE_POWER_SENSOR], RUNNING_FOR_SECONDS: RUNNING_FOR, STOPPED_FOR_SECONDS: STOPPED_FOR},
    )
    await wait(RUNNING_FOR + 1)
    await set_power(hass, FAKE_POWER_SENSOR, STANDBY_WATTS)
    await wait(STOPPED_FOR - 1)
    assert state_of(hass, RUNNING) == STATE_ON
    await wait(2)
    assert state_of(hass, RUNNING) == STATE_OFF


PLUG_C_WATTS = 50


async def test_power_adds_up_every_chosen_sensor(hass: HomeAssistant):
    await add_fake_plugs(hass, PLUG_A, PLUG_C)
    await set_power(hass, FAKE_POWER_SENSOR, RUNNING_WATTS)
    await set_power(hass, OTHER_POWER_SENSOR, PLUG_C_WATTS)
    await create_switch(
        hass, [PLUG_A, PLUG_C], **{TRACK_RUNNING: True, POWER_SENSORS: [FAKE_POWER_SENSOR, OTHER_POWER_SENSOR]}
    )
    assert float(state_of(hass, POWER)) == RUNNING_WATTS + PLUG_C_WATTS


async def test_an_offline_sensor_counts_as_nothing_while_the_others_report(hass: HomeAssistant):
    await add_fake_plugs(hass, PLUG_A, PLUG_C)
    await set_power(hass, FAKE_POWER_SENSOR, RUNNING_WATTS)
    await set_power(hass, OTHER_POWER_SENSOR, PLUG_C_WATTS)
    await create_switch(
        hass, [PLUG_A, PLUG_C], **{TRACK_RUNNING: True, POWER_SENSORS: [FAKE_POWER_SENSOR, OTHER_POWER_SENSOR]}
    )
    await set_power(hass, OTHER_POWER_SENSOR, STATE_UNAVAILABLE)
    assert float(state_of(hass, POWER)) == RUNNING_WATTS

    await set_power(hass, FAKE_POWER_SENSOR, STATE_UNAVAILABLE)
    assert state_of(hass, POWER) == STATE_UNAVAILABLE


async def test_turning_energy_off_keeps_running(hass: HomeAssistant):
    await add_fake_plugs(hass, PLUG_A)
    switch_id = await create_switch(
        hass, [PLUG_A], **{TRACK_RUNNING: True, TRACK_ENERGY: True, POWER_SENSORS: [FAKE_POWER_SENSOR]}
    )
    assert hass.states.get(ENERGY) is not None
    await change_switch(hass, switch_id, **{TRACK_ENERGY: False})
    assert hass.states.get(ENERGY) is None
    assert hass.states.get(RUNNING) is not None


async def test_turning_both_off_removes_running_power_and_energy(hass: HomeAssistant):
    await add_fake_plugs(hass, PLUG_A)
    switch_id = await create_switch(
        hass, [PLUG_A], **{TRACK_RUNNING: True, TRACK_ENERGY: True, POWER_SENSORS: [FAKE_POWER_SENSOR]}
    )
    await change_switch(hass, switch_id, **{TRACK_RUNNING: False, TRACK_ENERGY: False})
    assert hass.states.get(RUNNING) is None
    assert hass.states.get(POWER) is None
    assert hass.states.get(ENERGY) is None
    assert hass.states.get(THE_SWITCH) is not None


async def test_automatic_schedule_switch_keeps_its_state_after_restart(hass: HomeAssistant):
    """Restarting Home Assistant must not quietly re-enable a paused schedule or a packed-away switch."""
    mock_restore_cache(hass, [State(AUTOMATIC_SCHEDULE, STATE_OFF), State(IN_SERVICE, STATE_OFF)])
    await add_fake_plugs(hass, PLUG_A)
    await create_switch(hass, [PLUG_A], **{SCHEDULE_SWITCH: True})
    assert state_of(hass, AUTOMATIC_SCHEDULE) == STATE_OFF
    assert state_of(hass, IN_SERVICE) == STATE_OFF
    assert state_of(hass, THE_SWITCH) == STATE_UNAVAILABLE


async def test_energy_total_carries_on_after_restart(hass: HomeAssistant):
    mock_restore_cache_with_extra_data(
        hass,
        [(State(ENERGY, str(SAVED_KILOWATT_HOURS)), {"native_value": SAVED_KILOWATT_HOURS, "native_unit_of_measurement": KILOWATT_HOURS})],
    )
    await add_fake_plugs(hass, PLUG_A)
    await create_switch(hass, [PLUG_A], **{TRACK_ENERGY: True, POWER_SENSORS: [FAKE_POWER_SENSOR]})
    assert float(state_of(hass, ENERGY)) == SAVED_KILOWATT_HOURS


async def test_energy_keeps_counting_after_a_reading_that_is_not_a_number(hass: HomeAssistant, freezer):
    await add_fake_plugs(hass, PLUG_A)
    await set_power(hass, FAKE_POWER_SENSOR, ONE_KILOWATT)
    await create_switch(hass, [PLUG_A], **{TRACK_ENERGY: True, POWER_SENSORS: [FAKE_POWER_SENSOR]})
    freezer.tick(ONE_HOUR)
    await set_power(hass, FAKE_POWER_SENSOR, "nan")
    assert float(state_of(hass, ENERGY)) == pytest.approx(ONE_KILOWATT_HOUR)

    await set_power(hass, FAKE_POWER_SENSOR, ONE_KILOWATT)
    freezer.tick(ONE_HOUR)
    await set_power(hass, FAKE_POWER_SENSOR, 0)
    assert float(state_of(hass, ENERGY)) == pytest.approx(2 * ONE_KILOWATT_HOUR)


async def test_energy_carries_over_after_plug_swap(hass: HomeAssistant, freezer):
    await add_fake_plugs(hass, PLUG_A, PLUG_C)
    await set_power(hass, FAKE_POWER_SENSOR, ONE_KILOWATT)
    switch_id = await create_switch(hass, [PLUG_A], **{TRACK_ENERGY: True, POWER_SENSORS: [FAKE_POWER_SENSOR]})
    freezer.tick(ONE_HOUR)
    await set_power(hass, FAKE_POWER_SENSOR, 0)
    assert float(state_of(hass, ENERGY)) == pytest.approx(ONE_KILOWATT_HOUR)

    await change_switch(hass, switch_id, **{PLUGS: [PLUG_C], POWER_SENSORS: [OTHER_POWER_SENSOR]})
    assert float(state_of(hass, ENERGY)) == pytest.approx(ONE_KILOWATT_HOUR)


async def test_after_a_change_the_old_switch_no_longer_listens(hass: HomeAssistant):
    """RolePlug restarts after each change. Old ones still listening would pile up."""
    await add_fake_plugs(hass, PLUG_A)
    await set_power(hass, FAKE_POWER_SENSOR, 1)
    dehumidifier = await save_switch(hass, "Basement", [PLUG_A], **{TRACK_ENERGY: True, POWER_SENSORS: [FAKE_POWER_SENSOR]})
    old = running_switch(hass, dehumidifier)
    await change_switch(hass, dehumidifier, icon="mdi:fan")
    await set_plug(hass, PLUG_A, STATE_ON)
    await set_power(hass, FAKE_POWER_SENSOR, 2)
    assert running_switch(hass, dehumidifier) is not old
    assert (old.watts, old.plug_states) == (1, {PLUG_A: STATE_OFF})
    assert running_switch(hass, dehumidifier).watts == 2
