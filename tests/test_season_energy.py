"""Energy this season: the rule (season_energy.py), then end to end."""

from datetime import date, datetime, timedelta

import pytest
from homeassistant.const import STATE_UNKNOWN
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import async_fire_time_changed

from custom_components.roleplug.panel_api import DATES_CHANGE
from custom_components.roleplug.season_energy import (
    CARRIES_ON,
    IS_REMOVED,
    STARTS_AGAIN,
    STOPS,
    SeasonEnergy,
    in_season,
)
from custom_components.roleplug.settings_keys import (
    IN_SERVICE_FROM,
    IN_SERVICE_UNTIL,
    POWER_SENSORS,
    TRACK_ENERGY,
)

from .fake_plugs import PLUG_A, TURN_OFF, TURN_ON, add_fake_plugs, set_power
from .roleplug_setup import change_switch, create_switch, roleplug_entry
from .test_groups_as_plugs import press, state_of
from .test_panel import ask, start_web_server

DEC_1, DEC_10, JAN_6 = "12-01", "12-10", "01-06"
ALL_YEAR = ("01-01", "12-31")


# ── The rule ──────────────────────────────────────────────────────────────
@pytest.mark.parametrize(("today", "starts", "ends", "expected"), [
    (date(2026, 11, 30), DEC_1, JAN_6, False),
    (date(2026, 12, 1), DEC_1, JAN_6, True),
    (date(2027, 1, 6), DEC_1, JAN_6, True),
    (date(2027, 1, 7), DEC_1, JAN_6, False),
    (date(2026, 7, 1), DEC_1, None, True),  # only a first day: until it comes round again
    (date(2026, 7, 1), *ALL_YEAR, True),
    (date(2027, 1, 1), *ALL_YEAR, True),
])
def test_when_it_is_the_season(today, starts, ends, expected):
    assert in_season(today, starts, ends) == expected


def test_a_first_day_that_cannot_be_read_starts_no_season():
    assert in_season(date(2026, 12, 10), "13-45", JAN_6) is False


def counted(first: date, starts: str = DEC_1, ends: str | None = JAN_6, *later: date) -> SeasonEnergy:
    """A count that began on the first of these days, and has seen the midnights of the others."""
    season = SeasonEnergy()
    for day in (first, *later):
        season.new_day(day, starts, ends, 0)
    return season


DEC_20, JAN_20 = date(2026, 12, 20), date(2027, 1, 20)


@pytest.mark.parametrize(("first", "dates", "today", "expected"), [
    (date(2026, 12, 1), (DEC_1, JAN_6), date(2027, 1, 3), CARRIES_ON),  # over New Year
    (date(2026, 12, 1), (DEC_1, JAN_6), date(2027, 12, 1), STARTS_AGAIN),  # a year later
    (DEC_20, (DEC_1, JAN_6), date(2027, 12, 4), STARTS_AGAIN),  # a year later, off on the day itself
    (date(2026, 1, 1), ALL_YEAR, date(2026, 12, 31), CARRIES_ON),
    (date(2026, 1, 1), ALL_YEAR, date(2027, 1, 1), STARTS_AGAIN),
    (date(2025, 12, 1), (DEC_1, None), date(2026, 11, 30), CARRIES_ON),
    (date(2025, 12, 1), (DEC_1, None), date(2026, 12, 1), STARTS_AGAIN),
])
def test_it_starts_from_zero_once_a_season(first, dates, today, expected):
    assert counted(first, *dates).what_happens(today, *dates) == expected


@pytest.mark.parametrize(("new_dates", "expected"), [
    ((DEC_1, "01-10"), CARRIES_ON),  # last day later
    ((DEC_1, "12-28"), CARRIES_ON),  # last day sooner
    ((DEC_1, None), CARRIES_ON),
    ((DEC_10, JAN_6), CARRIES_ON),  # first day later, but past
    ((DEC_10, None), CARRIES_ON),
    (("11-25", JAN_6), CARRIES_ON),  # first day sooner
    (("12-24", JAN_6), STOPS),  # first day still to come
    ((DEC_1, "12-15"), STOPS),  # last day already past
    (("02-01", "02-14"), STOPS),  # another time of year
    ((None, JAN_6), IS_REMOVED),
    ((None, None), IS_REMOVED),
])
def test_changing_the_dates_during_a_season(new_dates, expected):
    assert counted(date(2026, 12, 1)).what_happens(DEC_20, *new_dates) == expected


def test_a_first_day_moved_halfway_only_counts_as_moved_once():
    season = counted(date(2026, 12, 1))
    season.new_day(DEC_20, DEC_10, JAN_6, 0)
    assert season.what_happens(date(2026, 12, 21), DEC_10, JAN_6) == CARRIES_ON
    assert season.what_happens(date(2027, 12, 10), DEC_10, JAN_6) == STARTS_AGAIN


def test_dates_changed_by_mistake_and_put_back_lose_nothing():
    season = counted(date(2026, 12, 1))
    season.new_day(DEC_20, "02-01", "02-14", 0)
    assert season.what_happens(DEC_20, DEC_1, JAN_6) == CARRIES_ON


def test_a_first_day_moved_earlier_before_the_season_doesnt_fill_in_the_days_before():
    """The README's example: on December 6, December 7 becomes December 1."""
    season = counted(date(2025, 12, 7), "12-07", JAN_6, date(2026, 1, 7), date(2026, 12, 6))
    season.new_day(date(2026, 12, 6), DEC_1, JAN_6, 0)
    assert season.counted_from == date(2026, 12, 6)
    assert season.kilowatt_hours == 0


def test_a_wrong_date_corrected_after_the_season_keeps_its_number():
    season = counted(date(2026, 12, 1))
    season.new_day(DEC_20, "02-01", "02-14", 0)
    assert season.what_happens(JAN_20, DEC_1, JAN_6) == STOPS


def test_a_wrong_date_corrected_after_a_new_count_began_keeps_the_new_count():
    season = counted(date(2026, 12, 1))
    for day in (DEC_20, date(2026, 12, 24)):
        season.new_day(day, "12-24", JAN_6, 0)
    season.new_day(date(2026, 12, 26), DEC_1, JAN_6, 0)
    assert season.counted_from == date(2026, 12, 24)


@pytest.mark.parametrize("changed_on", [DEC_20, JAN_20])
def test_moved_to_another_time_of_year_the_next_season_starts_from_zero(changed_on):
    """Christmas's energy isn't Valentine's."""
    season = counted(date(2026, 12, 1), DEC_1, JAN_6, changed_on)
    season.new_day(changed_on, "02-01", "02-14", 0)
    assert season.what_happens(date(2027, 2, 1), "02-01", "02-14") == STARTS_AGAIN


def test_a_first_day_still_to_come_starts_from_zero_when_it_comes():
    season = counted(date(2026, 12, 1))
    season.new_day(DEC_20, "12-24", JAN_6, 0)
    assert season.what_happens(date(2026, 12, 24), "12-24", JAN_6) == STARTS_AGAIN


def test_energy_used_up_to_midnight_belongs_to_the_season_that_ends():
    hour = 3600
    season = SeasonEnergy()
    season.new_day(date(2027, 1, 6), DEC_1, JAN_6, 0)
    season.new_reading(1000, 0)
    season.new_day(date(2027, 1, 7), DEC_1, JAN_6, hour)
    season.new_reading(1000, hour)
    season.new_reading(1000, 5 * hour)
    assert season.kilowatt_hours == pytest.approx(1)


# ── End to end ────────────────────────────────────────────────────────────
CHRISTMAS = "Christmas"
IN_SERVICE, ENERGY = "switch.christmas_in_service", "sensor.christmas_energy"
THIS_SEASON = "sensor.christmas_energy_this_season"
POWER_SENSOR = "sensor.leds_power"
ONE_KILOWATT = 1000
ONE_HOUR = timedelta(hours=1)
DATES = {IN_SERVICE_FROM: DEC_1, IN_SERVICE_UNTIL: JAN_6}


async def go_to(hass: HomeAssistant, freezer, *when: int) -> None:
    """Without the time in between passing for RolePlug's clock: that would be weeks of power."""
    await set_power(hass, POWER_SENSOR, 0)
    freezer.move_to(datetime(*when, tzinfo=dt_util.get_default_time_zone()))
    async_fire_time_changed(hass, dt_util.utcnow())
    await hass.async_block_till_done()


async def use_one_kilowatt_hour(hass: HomeAssistant, freezer) -> None:
    await set_power(hass, POWER_SENSOR, ONE_KILOWATT)
    freezer.tick(ONE_HOUR)
    await set_power(hass, POWER_SENSOR, 0)


async def christmas(hass: HomeAssistant, freezer, *when: int, **settings) -> str:
    freezer.move_to(datetime(*when, tzinfo=dt_util.get_default_time_zone()))
    await add_fake_plugs(hass, PLUG_A)
    await set_power(hass, POWER_SENSOR, 0)
    return await create_switch(
        hass, CHRISTMAS, [PLUG_A], **{TRACK_ENERGY: True, POWER_SENSORS: [POWER_SENSOR], **DATES, **settings}
    )


async def restart(hass: HomeAssistant) -> None:
    assert await hass.config_entries.async_reload(roleplug_entry(hass).entry_id)
    await hass.async_block_till_done()


def used(hass: HomeAssistant) -> tuple[float, str]:
    state = hass.states.get(THIS_SEASON)
    return float(state.state), state.attributes["counted_from"]


async def test_a_season_from_start_to_the_next_one(hass: HomeAssistant, freezer):
    await christmas(hass, freezer, 2026, 11, 20, 12)
    assert state_of(hass, THIS_SEASON) == STATE_UNKNOWN
    await go_to(hass, freezer, 2026, 12, 1, 0, 0, 1)
    await use_one_kilowatt_hour(hass, freezer)
    await go_to(hass, freezer, 2027, 1, 7, 0, 0, 1)
    assert used(hass) == (1, "2026-12-01")

    await press(hass, TURN_ON, IN_SERVICE)  # a party in summer
    await use_one_kilowatt_hour(hass, freezer)
    assert used(hass) == (1, "2026-12-01")

    await go_to(hass, freezer, 2027, 12, 1, 0, 0, 1)
    assert used(hass) == (0, "2027-12-01")
    assert float(state_of(hass, ENERGY)) == 2


async def test_in_service_by_hand_and_a_restart_dont_start_it_again(hass: HomeAssistant, freezer):
    await christmas(hass, freezer, 2026, 12, 20, 12)
    await use_one_kilowatt_hour(hass, freezer)
    await press(hass, TURN_OFF, IN_SERVICE)
    await press(hass, TURN_ON, IN_SERVICE)
    freezer.tick(timedelta(days=2))
    await restart(hass)
    await use_one_kilowatt_hour(hass, freezer)
    assert used(hass) == (2, "2026-12-20")


async def test_a_season_that_started_while_home_assistant_was_off(hass: HomeAssistant, freezer):
    await christmas(hass, freezer, 2026, 12, 20, 12)
    await use_one_kilowatt_hour(hass, freezer)
    freezer.move_to(datetime(2027, 12, 4, 12, tzinfo=dt_util.get_default_time_zone()))
    await restart(hass)
    assert used(hass) == (0, "2027-12-04")


async def test_changing_the_dates_halfway_keeps_the_count(hass: HomeAssistant, freezer):
    switch_id = await christmas(hass, freezer, 2026, 12, 20, 12)
    await use_one_kilowatt_hour(hass, freezer)
    await change_switch(hass, switch_id, **{IN_SERVICE_FROM: DEC_10, IN_SERVICE_UNTIL: "01-10"})
    assert used(hass) == (1, "2026-12-20")


async def test_a_first_day_removed_and_put_back_carries_on(hass: HomeAssistant, freezer):
    """Home Assistant keeps the numbers of a removed sensor for a week."""
    switch_id = await christmas(hass, freezer, 2026, 12, 20, 12)
    await use_one_kilowatt_hour(hass, freezer)
    await change_switch(hass, switch_id, **{IN_SERVICE_FROM: None})
    assert hass.states.get(THIS_SEASON) is None
    await change_switch(hass, switch_id, **{IN_SERVICE_FROM: DEC_1})
    assert used(hass) == (1, "2026-12-20")


@pytest.mark.expect_in_log("not a valid value at 'in_service_from'")
async def test_the_page_can_ask_what_new_dates_would_do(hass: HomeAssistant, hass_ws_client):
    await start_web_server(hass)
    await add_fake_plugs(hass, PLUG_A)
    all_year = {IN_SERVICE_FROM: ALL_YEAR[0], IN_SERVICE_UNTIL: ALL_YEAR[1]}
    counting = await create_switch(hass, CHRISTMAS, [PLUG_A], **{TRACK_ENERGY: True, POWER_SENSORS: [POWER_SENSOR], **all_year})
    without = await create_switch(hass, "Tree", [PLUG_A])
    no_dates = {IN_SERVICE_FROM: None, IN_SERVICE_UNTIL: None}
    for switch_id, dates, expected in ((counting, all_year, CARRIES_ON), (counting, no_dates, IS_REMOVED), (without, all_year, None)):
        reply = await ask(hass, hass_ws_client, DATES_CHANGE, switch_id=switch_id, **dates)
        assert reply["result"] == {"energy_this_season": expected}
    refused = await ask(hass, hass_ws_client, DATES_CHANGE, switch_id=counting, **{**all_year, IN_SERVICE_FROM: "13-45"})
    assert not refused["success"]


async def test_only_with_energy_and_a_first_day(hass: HomeAssistant, freezer):
    switch_id = await christmas(hass, freezer, 2026, 12, 20, 12, **{IN_SERVICE_FROM: None})
    assert hass.states.get(THIS_SEASON) is None
    await change_switch(hass, switch_id, **{IN_SERVICE_FROM: DEC_1})
    assert used(hass) == (0, "2026-12-20")
    await change_switch(hass, switch_id, **{IN_SERVICE_FROM: None})
    assert hass.states.get(THIS_SEASON) is None


async def test_the_energy_dashboard_does_not_offer_it(hass: HomeAssistant, freezer):
    """It would be the same energy a second time. The dashboard only takes sensors with a state class."""
    await christmas(hass, freezer, 2026, 12, 20, 12)
    assert "state_class" in hass.states.get(ENERGY).attributes
    assert "state_class" not in hass.states.get(THIS_SEASON).attributes


async def test_at_midnight_the_new_season_shows_zero_without_waiting_for_a_reading(hass: HomeAssistant, freezer):
    await christmas(hass, freezer, 2026, 11, 20, 12)
    await press(hass, TURN_ON, IN_SERVICE)
    freezer.move_to(datetime(2026, 12, 1, 0, 0, 1, tzinfo=dt_util.get_default_time_zone()))
    async_fire_time_changed(hass, dt_util.utcnow())
    await hass.async_block_till_done()
    assert used(hass) == (0, "2026-12-01")
