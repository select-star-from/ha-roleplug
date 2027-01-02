"""End-to-end tests for shared plugs: several switches may share a plug, only one is in service.

The rule these tests keep in place: whatever path you take (the In service toggle,
the Shared plugs section, the Put in service action, a restart, a setup edit),
two switches sharing a plug are never in service at the same time.
"""

from datetime import timedelta

import pytest
from homeassistant.auth.const import (
    GROUP_ID_ADMIN,
    GROUP_ID_READ_ONLY,
    GROUP_ID_USER,
)
from homeassistant.const import STATE_OFF, STATE_ON, STATE_UNAVAILABLE
from homeassistant.core import Context, HomeAssistant, State
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.exceptions import (
    ServiceValidationError,
    Unauthorized,
    UnknownUser,
)
from homeassistant.helpers.event import async_track_state_change_event
from pytest_homeassistant.common import (
    async_fire_time_changed,
    mock_restore_cache,
)

from custom_components.roleplug.settings_keys import (
    DEFAULT_RUNNING_FOR_SECONDS,
    DOMAIN,
    PLUGS,
    POWER_SENSORS,
    TRACK_ENERGY,
    TRACK_RUNNING,
)

from .fake_plugs import PLUG_A, PLUG_B, POWER_SENSOR, add_fake_plugs, set_power
from .roleplug_setup import (
    MENU_CHOICE,
    answer,
    change_switch,
    create_switch,
    open_edit_setup,
    settings_of,
)

LEDS = PLUG_A
OTHER_PLUG = PLUG_B
CHRISTMAS = "Christmas Lights"
VALENTINES = "Valentines Lights"
GARDEN = "Garden Lights"
CHRISTMAS_IN_SERVICE = "switch.christmas_lights_in_service"
VALENTINES_IN_SERVICE = "switch.valentines_lights_in_service"
GARDEN_IN_SERVICE = "switch.garden_lights_in_service"
VALENTINES_SWITCH = "switch.valentines_lights"
CHRISTMAS_ENERGY = "sensor.christmas_lights_energy"
VALENTINES_ENERGY = "sensor.valentines_lights_energy"
CHRISTMAS_RUNNING = "binary_sensor.christmas_lights_running"
OUT_OF_SERVICE = "out_of_service"
VALENTINES_RUNNING = "binary_sensor.valentines_lights_running"
JUST_OVER_THE_RUNNING_DELAY = timedelta(seconds=DEFAULT_RUNNING_FOR_SECONDS + 1)
ONE_KILOWATT = 1000
ONE_HOUR = timedelta(hours=1)
TWO_HOURS = timedelta(hours=2)
SHARED_PLUGS = "shared_plugs"
WHICH_IS_IN_SERVICE = "in_service"
NONE_IN_SERVICE = "none"


async def press(hass: HomeAssistant, service: str, entity_id: str) -> None:
    await hass.services.async_call("switch", service, {"entity_id": entity_id}, blocking=True)
    await hass.async_block_till_done()


async def put_in_service(hass: HomeAssistant, entity_id: str, user_id: str | None = None) -> None:
    await hass.services.async_call(
        DOMAIN, "put_in_service", {"entity_id": entity_id}, blocking=True, context=Context(user_id=user_id)
    )
    await hass.async_block_till_done()


def state_of(hass: HomeAssistant, entity_id: str) -> str:
    return hass.states.get(entity_id).state


def never_both_in_service(hass: HomeAssistant) -> bool:
    return not (
        state_of(hass, CHRISTMAS_IN_SERVICE) == STATE_ON
        and state_of(hass, VALENTINES_IN_SERVICE) == STATE_ON
    )


async def christmas_and_valentines(hass: HomeAssistant):
    """Christmas Lights first (in service), then Valentine's Lights on the same LEDs."""
    await add_fake_plugs(hass, LEDS, OTHER_PLUG)
    christmas = await create_switch(hass, CHRISTMAS, [LEDS])
    valentines = await create_switch(hass, VALENTINES, [LEDS])
    return christmas, valentines


async def test_two_switches_can_share_a_plug(hass: HomeAssistant):
    await christmas_and_valentines(hass)
    assert hass.states.get(CHRISTMAS_IN_SERVICE) is not None
    assert hass.states.get(VALENTINES_IN_SERVICE) is not None


async def test_new_switch_sharing_an_in_service_plug_starts_out_of_service(hass: HomeAssistant):
    await christmas_and_valentines(hass)
    assert state_of(hass, CHRISTMAS_IN_SERVICE) == STATE_ON
    assert state_of(hass, VALENTINES_IN_SERVICE) == STATE_OFF
    assert state_of(hass, VALENTINES_SWITCH) == STATE_UNAVAILABLE


async def test_new_switch_on_its_own_plug_starts_in_service(hass: HomeAssistant):
    await christmas_and_valentines(hass)
    await create_switch(hass, GARDEN, [OTHER_PLUG])
    assert state_of(hass, GARDEN_IN_SERVICE) == STATE_ON


async def test_in_service_toggle_refuses_while_another_switch_holds_the_plug(hass: HomeAssistant):
    await christmas_and_valentines(hass)
    with pytest.raises(ServiceValidationError) as refused:
        await press(hass, "turn_on", VALENTINES_IN_SERVICE)
    assert refused.value.translation_placeholders == {
        "plug": LEDS,
        "other_switch": CHRISTMAS,
        "this_switch": VALENTINES,
    }
    assert state_of(hass, VALENTINES_IN_SERVICE) == STATE_OFF
    assert never_both_in_service(hass)


async def test_in_service_toggle_works_once_the_other_is_out_of_service(hass: HomeAssistant):
    await christmas_and_valentines(hass)
    await press(hass, "turn_off", CHRISTMAS_IN_SERVICE)
    await press(hass, "turn_on", VALENTINES_IN_SERVICE)
    assert state_of(hass, VALENTINES_IN_SERVICE) == STATE_ON
    assert never_both_in_service(hass)


async def test_put_in_service_action_swaps_in_one_step(hass: HomeAssistant):
    await christmas_and_valentines(hass)
    await put_in_service(hass, VALENTINES_SWITCH)
    assert state_of(hass, VALENTINES_IN_SERVICE) == STATE_ON
    assert state_of(hass, CHRISTMAS_IN_SERVICE) == STATE_OFF


async def test_put_in_service_action_leaves_switches_on_other_plugs_alone(hass: HomeAssistant):
    await christmas_and_valentines(hass)
    await create_switch(hass, GARDEN, [OTHER_PLUG])
    await put_in_service(hass, VALENTINES_IN_SERVICE)
    assert state_of(hass, GARDEN_IN_SERVICE) == STATE_ON


async def test_put_in_service_action_refuses_other_entities(hass: HomeAssistant):
    await christmas_and_valentines(hass)
    with pytest.raises(ServiceValidationError):
        await put_in_service(hass, LEDS)


async def user_in(hass: HomeAssistant, group: str) -> str:
    """The first user is the owner, who may do everything, so there's one before this one."""
    await hass.auth.async_create_user("Owner", group_ids=[GROUP_ID_ADMIN])
    return (await hass.auth.async_create_user("Housemate", group_ids=[group])).id


async def test_an_ordinary_user_may_use_the_put_in_service_action(hass: HomeAssistant):
    await christmas_and_valentines(hass)
    await put_in_service(hass, VALENTINES_SWITCH, await user_in(hass, GROUP_ID_USER))
    assert state_of(hass, VALENTINES_IN_SERVICE) == STATE_ON


async def test_a_read_only_user_cannot_use_the_put_in_service_action(hass: HomeAssistant):
    await christmas_and_valentines(hass)
    with pytest.raises(Unauthorized):
        await put_in_service(hass, VALENTINES_SWITCH, await user_in(hass, GROUP_ID_READ_ONLY))
    assert state_of(hass, VALENTINES_IN_SERVICE) == STATE_OFF
    assert state_of(hass, CHRISTMAS_IN_SERVICE) == STATE_ON


async def test_a_user_who_is_gone_cannot_use_the_put_in_service_action(hass: HomeAssistant):
    await christmas_and_valentines(hass)
    with pytest.raises(UnknownUser):
        await put_in_service(hass, VALENTINES_SWITCH, "deleted_user")


async def test_shared_plugs_section_only_appears_when_plugs_are_shared(hass: HomeAssistant):
    await add_fake_plugs(hass, LEDS, OTHER_PLUG)
    garden = await create_switch(hass, GARDEN, [OTHER_PLUG])
    result = await open_edit_setup(hass, garden)
    assert SHARED_PLUGS not in result["menu_options"]


async def test_shared_plugs_section_swaps_which_switch_is_in_service(hass: HomeAssistant):
    christmas, valentines = await christmas_and_valentines(hass)
    result = await open_edit_setup(hass, christmas)
    assert SHARED_PLUGS in result["menu_options"]
    result = await answer(hass, result, {MENU_CHOICE: SHARED_PLUGS})
    result = await answer(hass, result, {WHICH_IS_IN_SERVICE: valentines})
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.ABORT
    assert state_of(hass, VALENTINES_IN_SERVICE) == STATE_ON
    assert state_of(hass, CHRISTMAS_IN_SERVICE) == STATE_OFF


async def test_shared_plugs_section_can_take_them_all_out_of_service(hass: HomeAssistant):
    christmas, _ = await christmas_and_valentines(hass)
    result = await open_edit_setup(hass, christmas)
    result = await answer(hass, result, {MENU_CHOICE: SHARED_PLUGS})
    await answer(hass, result, {WHICH_IS_IN_SERVICE: NONE_IN_SERVICE})
    await hass.async_block_till_done()
    assert state_of(hass, CHRISTMAS_IN_SERVICE) == STATE_OFF
    assert state_of(hass, VALENTINES_IN_SERVICE) == STATE_OFF


async def test_restart_never_brings_back_two_in_service(hass: HomeAssistant):
    """Even if both were somehow saved as in service, only the first to start gets it."""
    mock_restore_cache(
        hass, [State(CHRISTMAS_IN_SERVICE, STATE_ON), State(VALENTINES_IN_SERVICE, STATE_ON)]
    )
    await christmas_and_valentines(hass)
    assert state_of(hass, CHRISTMAS_IN_SERVICE) == STATE_ON
    assert state_of(hass, VALENTINES_IN_SERVICE) == STATE_OFF


async def test_removing_the_shared_plug_ends_the_sharing(hass: HomeAssistant):
    _christmas, valentines = await christmas_and_valentines(hass)
    await change_switch(hass, valentines, **{PLUGS: [OTHER_PLUG]})
    await press(hass, "turn_on", VALENTINES_IN_SERVICE)
    assert state_of(hass, VALENTINES_IN_SERVICE) == STATE_ON
    assert state_of(hass, CHRISTMAS_IN_SERVICE) == STATE_ON


HOW_TO_FIX_IT = "how_to_fix_it"
TAKE_THIS_ONE_OUT = "take_this_switch_out_of_service"
TAKE_THE_OTHERS_OUT = "take_the_other_switches_out_of_service"


async def add_the_leds_to_an_in_service_valentines(hass: HomeAssistant):
    """Valentine's Lights in service on another plug, then try to add the LEDs Christmas Lights holds."""
    await add_fake_plugs(hass, LEDS, OTHER_PLUG)
    await create_switch(hass, CHRISTMAS, [LEDS])
    valentines = await create_switch(hass, VALENTINES, [OTHER_PLUG])
    result = await open_edit_setup(hass, valentines)
    result = await answer(hass, result, {MENU_CHOICE: "plugs"})
    result = await answer(hass, result, {PLUGS: [OTHER_PLUG, LEDS], "shows_on_when": "any"})
    return valentines, result


def suggested_value(result, field: str):
    for key in result["data_schema"].schema:
        if key == field:
            return (key.description or {}).get("suggested_value")
    return None


async def test_conflict_keeps_your_plug_choices_and_offers_how_to_fix_it(hass: HomeAssistant):
    _, result = await add_the_leds_to_an_in_service_valentines(hass)
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {PLUGS: "plug_is_in_service_elsewhere"}
    assert suggested_value(result, PLUGS) == [OTHER_PLUG, LEDS]
    assert HOW_TO_FIX_IT in result["data_schema"].schema


async def test_how_to_fix_it_appears_only_when_there_is_a_conflict(hass: HomeAssistant):
    await add_fake_plugs(hass, LEDS, OTHER_PLUG)
    garden = await create_switch(hass, GARDEN, [OTHER_PLUG])
    result = await open_edit_setup(hass, garden)
    result = await answer(hass, result, {MENU_CHOICE: "plugs"})
    assert HOW_TO_FIX_IT not in result["data_schema"].schema


async def test_fixing_it_by_taking_this_switch_out_saves_the_plugs(hass: HomeAssistant):
    valentines, result = await add_the_leds_to_an_in_service_valentines(hass)
    result = await answer(hass, result, {PLUGS: [OTHER_PLUG, LEDS], "shows_on_when": "any", HOW_TO_FIX_IT: TAKE_THIS_ONE_OUT})
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.ABORT
    assert settings_of(hass, valentines)[PLUGS] == [OTHER_PLUG, LEDS]
    assert state_of(hass, VALENTINES_IN_SERVICE) == STATE_OFF
    assert state_of(hass, CHRISTMAS_IN_SERVICE) == STATE_ON


async def test_fixing_it_by_taking_the_other_switch_out_saves_the_plugs(hass: HomeAssistant):
    valentines, result = await add_the_leds_to_an_in_service_valentines(hass)
    result = await answer(hass, result, {PLUGS: [OTHER_PLUG, LEDS], "shows_on_when": "any", HOW_TO_FIX_IT: TAKE_THE_OTHERS_OUT})
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.ABORT
    assert settings_of(hass, valentines)[PLUGS] == [OTHER_PLUG, LEDS]
    assert state_of(hass, VALENTINES_IN_SERVICE) == STATE_ON
    assert state_of(hass, CHRISTMAS_IN_SERVICE) == STATE_OFF
    assert never_both_in_service(hass)


async def test_how_to_fix_it_is_ignored_once_there_is_no_conflict(hass: HomeAssistant):
    """Changed your mind and removed the shared plug: the choice is ignored and nobody is taken out."""
    _valentines, result = await add_the_leds_to_an_in_service_valentines(hass)
    result = await answer(hass, result, {PLUGS: [OTHER_PLUG], "shows_on_when": "any", HOW_TO_FIX_IT: TAKE_THE_OTHERS_OUT})
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.ABORT
    assert state_of(hass, VALENTINES_IN_SERVICE) == STATE_ON
    assert state_of(hass, CHRISTMAS_IN_SERVICE) == STATE_ON


# ── Energy: only the switch in service counts it ──────────────────────────
def energy_of(hass: HomeAssistant, entity_id: str) -> float:
    return float(state_of(hass, entity_id))


async def christmas_and_valentines_tracking_energy(hass: HomeAssistant) -> None:
    """Both follow the LEDs' one power sensor, which reads a steady kilowatt. Christmas is in service."""
    await add_fake_plugs(hass, LEDS)
    await set_power(hass, POWER_SENSOR, ONE_KILOWATT)
    tracking_energy = {TRACK_ENERGY: True, POWER_SENSORS: [POWER_SENSOR]}
    await create_switch(hass, CHRISTMAS, [LEDS], **tracking_energy)
    await create_switch(hass, VALENTINES, [LEDS], **tracking_energy)


async def test_an_out_of_service_switch_does_not_count_the_shared_plugs_energy(hass: HomeAssistant, freezer):
    await christmas_and_valentines_tracking_energy(hass)
    freezer.tick(ONE_HOUR)
    await set_power(hass, POWER_SENSOR, 0)
    assert energy_of(hass, CHRISTMAS_ENERGY) == pytest.approx(1.0)
    assert energy_of(hass, VALENTINES_ENERGY) == 0


async def test_swapping_which_is_in_service_splits_the_energy_at_that_moment(hass: HomeAssistant, freezer):
    """The power never changes, so no new reading arrives to mark the swap: the swap itself has to."""
    await christmas_and_valentines_tracking_energy(hass)
    freezer.tick(ONE_HOUR)
    await put_in_service(hass, VALENTINES_IN_SERVICE)
    freezer.tick(TWO_HOURS)
    await set_power(hass, POWER_SENSOR, 0)
    assert energy_of(hass, CHRISTMAS_ENERGY) == pytest.approx(1.0)
    assert energy_of(hass, VALENTINES_ENERGY) == pytest.approx(2.0)


async def test_energy_carries_on_when_the_switch_is_back_in_service(hass: HomeAssistant, freezer):
    """Used, put away, used again: the hour it was away is the only one left out."""
    await christmas_and_valentines_tracking_energy(hass)
    freezer.tick(ONE_HOUR)
    await press(hass, "turn_off", CHRISTMAS_IN_SERVICE)
    freezer.tick(ONE_HOUR)
    await press(hass, "turn_on", CHRISTMAS_IN_SERVICE)
    freezer.tick(ONE_HOUR)
    await set_power(hass, POWER_SENSOR, 0)
    assert energy_of(hass, CHRISTMAS_ENERGY) == pytest.approx(2.0)


# ── Running: only the switch in service can be running ────────────────────
async def wait_out_the_running_delay(hass: HomeAssistant, freezer) -> None:
    freezer.tick(JUST_OVER_THE_RUNNING_DELAY)
    async_fire_time_changed(hass)
    await hass.async_block_till_done()


def says_out_of_service(hass: HomeAssistant, entity_id: str) -> bool:
    return hass.states.get(entity_id).attributes[OUT_OF_SERVICE]


async def christmas_and_valentines_showing_running(hass: HomeAssistant, freezer) -> None:
    """Both follow the LEDs' one power sensor, which stays well above the threshold. Christmas is in service."""
    await add_fake_plugs(hass, LEDS)
    await set_power(hass, POWER_SENSOR, ONE_KILOWATT)
    showing_running = {TRACK_RUNNING: True, POWER_SENSORS: [POWER_SENSOR]}
    await create_switch(hass, CHRISTMAS, [LEDS], **showing_running)
    await create_switch(hass, VALENTINES, [LEDS], **showing_running)
    await wait_out_the_running_delay(hass, freezer)


async def test_an_out_of_service_switch_is_not_running_while_another_uses_the_plug(hass: HomeAssistant, freezer):
    await christmas_and_valentines_showing_running(hass, freezer)
    assert state_of(hass, CHRISTMAS_RUNNING) == STATE_ON
    assert says_out_of_service(hass, CHRISTMAS_RUNNING) is False
    assert state_of(hass, VALENTINES_RUNNING) == STATE_OFF
    assert says_out_of_service(hass, VALENTINES_RUNNING) is True


async def test_running_goes_off_and_says_out_of_service_in_the_same_change(hass: HomeAssistant, freezer):
    """On to off normally means finished. An "it's finished" automation can tell this one apart only
    if the off itself already says out of service, not a later change."""
    await christmas_and_valentines_showing_running(hass, freezer)
    changes = []
    async_track_state_change_event(hass, [CHRISTMAS_RUNNING], lambda event: changes.append(event.data["new_state"]))
    await press(hass, "turn_off", CHRISTMAS_IN_SERVICE)
    assert [(change.state, change.attributes[OUT_OF_SERVICE]) for change in changes] == [(STATE_OFF, True)]


async def test_running_starts_after_the_delay_when_the_switch_goes_in_service(hass: HomeAssistant, freezer):
    """The power never changes, so going in service has to start the delay itself."""
    await christmas_and_valentines_showing_running(hass, freezer)
    await put_in_service(hass, VALENTINES_IN_SERVICE)
    assert state_of(hass, CHRISTMAS_RUNNING) == STATE_OFF
    assert state_of(hass, VALENTINES_RUNNING) == STATE_OFF
    await wait_out_the_running_delay(hass, freezer)
    assert state_of(hass, VALENTINES_RUNNING) == STATE_ON


async def test_shared_plugs_section_can_choose_the_switch_it_was_opened_from(hass: HomeAssistant):
    christmas, _ = await christmas_and_valentines(hass)
    await put_in_service(hass, VALENTINES_SWITCH)
    result = await answer(hass, await open_edit_setup(hass, christmas), {MENU_CHOICE: SHARED_PLUGS})
    await answer(hass, result, {WHICH_IS_IN_SERVICE: christmas})
    await hass.async_block_till_done()
    assert (state_of(hass, CHRISTMAS_IN_SERVICE), state_of(hass, VALENTINES_IN_SERVICE)) == (STATE_ON, STATE_OFF)


async def test_put_in_service_action_refuses_an_entity_that_does_not_exist(hass: HomeAssistant):
    await christmas_and_valentines(hass)
    with pytest.raises(ServiceValidationError):
        await put_in_service(hass, "switch.mistyped")


async def test_edit_setup_marks_only_the_switch_that_is_in_service(hass: HomeAssistant):
    christmas, _ = await christmas_and_valentines(hass)
    await put_in_service(hass, VALENTINES_SWITCH)
    shown = (await open_edit_setup(hass, christmas))["description_placeholders"]
    assert shown["shared_plugs"] == f"{CHRISTMAS}, {VALENTINES} (in service)"
