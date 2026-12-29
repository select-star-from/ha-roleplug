"""Energy this season: the rule (season_energy.py), then end to end."""

from datetime import date, datetime, timedelta

import pytest
from homeassistant.const import STATE_UNKNOWN
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import async_fire_time_changed

from custom_components.roleplug.season_energy import (
    SeasonEnergy,
    in_season,
    is_new_season,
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


@pytest.mark.parametrize(("today", "starts", "ends", "counted_from", "expected"), [
    (date(2026, 12, 20), DEC_1, JAN_6, None, True),  # just set up
    (date(2026, 12, 20), DEC_1, JAN_6, date(2026, 12, 1), False),
    (date(2027, 1, 3), DEC_1, JAN_6, date(2026, 12, 1), False),  # over New Year
    (date(2027, 12, 1), DEC_1, JAN_6, date(2026, 12, 1), True),  # a year later
    (date(2027, 12, 4), DEC_1, JAN_6, date(2026, 12, 20), True),  # off on the day itself
    (date(2026, 12, 20), DEC_10, JAN_6, date(2026, 12, 1), False),  # first day moved halfway
    (date(2027, 1, 7), DEC_1, "01-10", date(2026, 12, 1), False),  # last day moved
    (date(2027, 1, 1), *ALL_YEAR, date(2026, 1, 1), True),
    (date(2026, 11, 30), DEC_1, None, date(2025, 12, 1), False),
    (date(2026, 12, 1), DEC_1, None, date(2025, 12, 1), True),
])
def test_when_a_new_season_starts_from_zero(today, starts, ends, counted_from, expected):
    assert is_new_season(today, starts, ends, counted_from) == expected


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
