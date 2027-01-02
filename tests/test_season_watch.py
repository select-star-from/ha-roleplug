"""End-to-end tests for In service dates: the switch puts itself in and out of service."""

from datetime import datetime

from homeassistant.const import STATE_OFF, STATE_ON
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import async_fire_time_changed

from custom_components.roleplug.season_watch import dates_key, load_changes_made
from custom_components.roleplug.settings_keys import IN_SERVICE_FROM, IN_SERVICE_UNTIL

from .fake_plugs import PLUG_A, add_fake_plugs
from .roleplug_setup import change_switch, create_switch, roleplug_entry

LEDS = PLUG_A
CHRISTMAS = "Christmas Lights"
VALENTINES = "Valentines Lights"
CHRISTMAS_IN_SERVICE = "switch.christmas_lights_in_service"
VALENTINES_IN_SERVICE = "switch.valentines_lights_in_service"
CHRISTMAS_DATES = {IN_SERVICE_FROM: "12-01", IN_SERVICE_UNTIL: "01-06"}
VALENTINES_DATES = {IN_SERVICE_FROM: "02-01", IN_SERVICE_UNTIL: "02-14"}
YEAR = 2026
NEXT_YEAR = YEAR + 1
JANUARY, FEBRUARY, JULY, DECEMBER = 1, 2, 7, 12
FIRST, FOURTH, SIXTH, SEVENTH, TWENTIETH, THIRTY_FIRST = 1, 4, 6, 7, 20, 31
NOON = 12
MIDNIGHT = 0
SECOND_AFTER_MIDNIGHT = 1


def local_time(year: int, month: int, day: int, hour: int, second: int = 0) -> datetime:
    return datetime(year, month, day, hour, 0, second, tzinfo=dt_util.get_default_time_zone())


def in_service(hass: HomeAssistant, entity_id: str) -> str:
    return hass.states.get(entity_id).state


async def reload_roleplug(hass: HomeAssistant) -> None:
    """As after a restart: every switch starts again, and the changes made are only known from the saved file."""
    await load_changes_made(hass)
    await hass.config_entries.async_reload(roleplug_entry(hass).entry_id)
    await hass.async_block_till_done()


async def test_a_switch_set_up_mid_season_goes_in_service(hass: HomeAssistant, freezer):
    freezer.move_to(local_time(YEAR, DECEMBER, TWENTIETH, NOON))
    await add_fake_plugs(hass, LEDS)
    await create_switch(hass, CHRISTMAS, [LEDS], **CHRISTMAS_DATES)
    assert in_service(hass, CHRISTMAS_IN_SERVICE) == STATE_ON


async def test_a_switch_set_up_out_of_season_goes_out_of_service(hass: HomeAssistant, freezer):
    freezer.move_to(local_time(YEAR, JULY, FOURTH, NOON))
    await add_fake_plugs(hass, LEDS)
    await create_switch(hass, CHRISTMAS, [LEDS], **CHRISTMAS_DATES)
    assert in_service(hass, CHRISTMAS_IN_SERVICE) == STATE_OFF


async def test_turning_in_service_off_by_hand_sticks_after_a_restart(hass: HomeAssistant, freezer):
    freezer.move_to(local_time(YEAR, DECEMBER, TWENTIETH, NOON))
    await add_fake_plugs(hass, LEDS)
    await create_switch(hass, CHRISTMAS, [LEDS], **CHRISTMAS_DATES)
    await hass.services.async_call("switch", "turn_off", {"entity_id": CHRISTMAS_IN_SERVICE}, blocking=True)
    await reload_roleplug(hass)
    assert in_service(hass, CHRISTMAS_IN_SERVICE) == STATE_OFF


async def test_the_day_after_the_last_day_it_goes_out_of_service(hass: HomeAssistant, freezer):
    freezer.move_to(local_time(NEXT_YEAR, JANUARY, SIXTH, NOON))
    await add_fake_plugs(hass, LEDS)
    await create_switch(hass, CHRISTMAS, [LEDS], **CHRISTMAS_DATES)
    assert in_service(hass, CHRISTMAS_IN_SERVICE) == STATE_ON
    freezer.move_to(local_time(NEXT_YEAR, JANUARY, SEVENTH, MIDNIGHT, SECOND_AFTER_MIDNIGHT))
    async_fire_time_changed(hass, dt_util.utcnow())
    await hass.async_block_till_done()
    assert in_service(hass, CHRISTMAS_IN_SERVICE) == STATE_OFF


async def test_a_shared_plug_hands_over_on_the_first_day(hass: HomeAssistant, freezer):
    freezer.move_to(local_time(NEXT_YEAR, JANUARY, THIRTY_FIRST, NOON))
    await add_fake_plugs(hass, LEDS)
    await create_switch(hass, CHRISTMAS, [LEDS])
    await create_switch(hass, VALENTINES, [LEDS], **VALENTINES_DATES)
    assert in_service(hass, CHRISTMAS_IN_SERVICE) == STATE_ON
    assert in_service(hass, VALENTINES_IN_SERVICE) == STATE_OFF
    freezer.move_to(local_time(NEXT_YEAR, FEBRUARY, FIRST, MIDNIGHT, SECOND_AFTER_MIDNIGHT))
    async_fire_time_changed(hass, dt_util.utcnow())
    await hass.async_block_till_done()
    assert in_service(hass, VALENTINES_IN_SERVICE) == STATE_ON
    assert in_service(hass, CHRISTMAS_IN_SERVICE) == STATE_OFF


async def test_changing_the_dates_acts_on_the_new_ones(hass: HomeAssistant, freezer):
    freezer.move_to(local_time(YEAR, DECEMBER, TWENTIETH, NOON))
    await add_fake_plugs(hass, LEDS)
    christmas = await create_switch(hass, CHRISTMAS, [LEDS], **CHRISTMAS_DATES)
    await change_switch(hass, christmas, **VALENTINES_DATES)
    assert in_service(hass, CHRISTMAS_IN_SERVICE) == STATE_OFF


async def test_with_only_a_last_day_it_goes_out_of_service_the_day_after(hass: HomeAssistant, freezer):
    freezer.move_to(local_time(NEXT_YEAR, JANUARY, SIXTH, NOON))
    await add_fake_plugs(hass, LEDS)
    await create_switch(hass, CHRISTMAS, [LEDS], **{IN_SERVICE_UNTIL: CHRISTMAS_DATES[IN_SERVICE_UNTIL]})
    assert in_service(hass, CHRISTMAS_IN_SERVICE) == STATE_ON
    freezer.move_to(local_time(NEXT_YEAR, JANUARY, SEVENTH, MIDNIGHT, SECOND_AFTER_MIDNIGHT))
    async_fire_time_changed(hass, dt_util.utcnow())
    await hass.async_block_till_done()
    assert in_service(hass, CHRISTMAS_IN_SERVICE) == STATE_OFF


async def test_with_only_a_first_day_it_goes_in_service_that_day(hass: HomeAssistant, freezer):
    freezer.move_to(local_time(NEXT_YEAR, JANUARY, THIRTY_FIRST, NOON))
    await add_fake_plugs(hass, LEDS)
    await create_switch(hass, VALENTINES, [LEDS], **{IN_SERVICE_FROM: VALENTINES_DATES[IN_SERVICE_FROM]})
    await hass.services.async_call("switch", "turn_off", {"entity_id": VALENTINES_IN_SERVICE}, blocking=True)
    freezer.move_to(local_time(NEXT_YEAR, FEBRUARY, FIRST, MIDNIGHT, SECOND_AFTER_MIDNIGHT))
    async_fire_time_changed(hass, dt_util.utcnow())
    await hass.async_block_till_done()
    assert in_service(hass, VALENTINES_IN_SERVICE) == STATE_ON


def test_the_last_change_is_remembered_with_both_dates():
    """Saved in a file, and how a change to either date is noticed."""
    assert dates_key("12-01", "01-06") == "12-01/01-06"
    assert dates_key("12-01", None) == "12-01/"
    assert dates_key(None, "01-06") == "/01-06"
