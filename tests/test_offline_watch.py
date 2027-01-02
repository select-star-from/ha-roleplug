"""End-to-end tests: a plug that stays offline shows up in Home Assistant's Repairs."""

from datetime import timedelta

import pytest
from homeassistant.config_entries import ConfigEntryDisabler
from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry
from homeassistant.loader import async_get_integration
from pytest_homeassistant.common import async_fire_time_changed

from custom_components.roleplug.offline_watch import offline_watch
from custom_components.roleplug.settings_keys import (
    DOMAIN,
    NEVER,
    VIRTUAL_SWITCHES,
    WARN_OFFLINE_AFTER,
)

from .fake_plugs import (
    PLUG_A,
    PLUG_B,
    PLUG_C,
    TURN_OFF,
    TURN_ON,
    add_fake_plugs,
    set_plug,
    unplug,
)
from .plug_devices import StripWithChildDevices
from .roleplug_setup import change_switch, create_switch, roleplug_entry
from .test_groups_as_plugs import press

PLUG_WARNING = f"plug_offline_{PLUG_A}"
HUB_WARNING = "integration_offline_test"
PORCH_IN_SERVICE = "switch.porch_in_service"
ON = "on"


def warnings(hass: HomeAssistant) -> dict[str, bool]:
    """{id: whether it's ignored}"""
    return {
        issue.issue_id: issue.dismissed_version is not None
        for (domain, _), issue in issue_registry.async_get(hass).issues.items()
        if domain == DOMAIN and issue.active
    }


def words_in(hass: HomeAssistant, issue_id: str) -> dict[str, str]:
    """What the warning's text is filled in with."""
    return issue_registry.async_get(hass).async_get_issue(DOMAIN, issue_id).translation_placeholders


async def ignore(hass: HomeAssistant, issue_id: str, ignored: bool = True) -> None:
    issue_registry.async_ignore_issue(hass, DOMAIN, issue_id, ignored)
    await hass.async_block_till_done()


@pytest.fixture
def pass_hours(hass: HomeAssistant, freezer):
    async def pass_hours(hours: float) -> None:
        freezer.tick(timedelta(hours=hours, seconds=1))
        async_fire_time_changed(hass)
        await hass.async_block_till_done()

    return pass_hours


@pytest.fixture
async def porch(hass: HomeAssistant) -> str:
    """Porch on plug A. Plug B is in use too, so plug A isn't all there is."""
    await add_fake_plugs(hass, PLUG_A, PLUG_B, PLUG_C)
    await create_switch(hass, "Garden", [PLUG_B])
    return await create_switch(hass, "Porch", [PLUG_A])


async def test_a_day_offline_is_a_warning_until_it_is_back(hass: HomeAssistant, porch, pass_hours):
    await unplug(hass, PLUG_A)
    await pass_hours(23)
    assert warnings(hass) == {}
    await pass_hours(1)
    assert warnings(hass) == {PLUG_WARNING: False}
    issue = issue_registry.async_get(hass).async_get_issue(DOMAIN, PLUG_WARNING)
    assert issue.translation_placeholders["switches"] == "Porch"
    await set_plug(hass, PLUG_A, ON)
    assert warnings(hass) == {}


async def test_nothing_about_plugs_out_of_service_or_not_assigned(hass: HomeAssistant, porch, pass_hours):
    await press(hass, TURN_OFF, PORCH_IN_SERVICE)
    await unplug(hass, PLUG_A)
    await unplug(hass, PLUG_C)
    await pass_hours(48)
    assert warnings(hass) == {}


async def test_going_out_of_service_takes_the_warning_away(hass: HomeAssistant, porch, pass_hours):
    await unplug(hass, PLUG_A)
    await pass_hours(24)
    await press(hass, TURN_OFF, PORCH_IN_SERVICE)
    assert warnings(hass) == {}


async def test_ignored_stays_ignored_when_it_drops_out_again(hass: HomeAssistant, porch, pass_hours):
    await unplug(hass, PLUG_A)
    await pass_hours(24)
    await ignore(hass, PLUG_WARNING)
    await set_plug(hass, PLUG_A, ON)
    assert warnings(hass) == {}
    await unplug(hass, PLUG_A)
    await pass_hours(24)
    assert warnings(hass) == {PLUG_WARNING: True}
    await ignore(hass, PLUG_WARNING, ignored=False)
    assert warnings(hass) == {PLUG_WARNING: False}


async def test_back_in_service_is_a_fresh_start_for_ignored_ones(hass: HomeAssistant, porch, pass_hours):
    await unplug(hass, PLUG_A)
    await pass_hours(24)
    await ignore(hass, PLUG_WARNING)
    await press(hass, TURN_OFF, PORCH_IN_SERVICE)
    await press(hass, TURN_ON, PORCH_IN_SERVICE)
    assert warnings(hass) == {}, "it gets a day to come online"
    await pass_hours(24)
    assert warnings(hass) == {PLUG_WARNING: False}


async def test_putting_a_group_back_in_service_is_a_fresh_start_too(hass: HomeAssistant, porch, pass_hours):
    await create_switch(hass, "Christmas", [], **{VIRTUAL_SWITCHES: [porch]})
    await unplug(hass, PLUG_A)
    await pass_hours(24)
    await ignore(hass, PLUG_WARNING)
    await press(hass, TURN_OFF, "switch.christmas_in_service")
    await press(hass, TURN_ON, "switch.christmas_in_service")
    await pass_hours(24)
    assert warnings(hass) == {PLUG_WARNING: False}


async def test_every_plug_of_a_hub_is_one_warning_and_can_be_ignored(hass: HomeAssistant, porch, pass_hours):
    await unplug(hass, PLUG_A)
    await unplug(hass, PLUG_B)
    await pass_hours(24)
    assert warnings(hass) == {HUB_WARNING: False}
    await ignore(hass, HUB_WARNING)
    assert set(warnings(hass).values()) == {True}
    await set_plug(hass, PLUG_B, ON)
    assert warnings(hass) == {PLUG_WARNING: True}, "one back doesn't bring up the others"


async def test_changing_a_switch_does_not_start_the_day_again(hass: HomeAssistant, porch, pass_hours):
    """RolePlug restarts all its switches after a change to one."""
    await unplug(hass, PLUG_A)
    await pass_hours(20)
    await change_switch(hass, porch, icon="mdi:porch-light")
    await pass_hours(4)
    assert warnings(hass) == {PLUG_WARNING: False}
    await ignore(hass, PLUG_WARNING)
    await change_switch(hass, porch, icon="mdi:lamp")
    assert warnings(hass) == {PLUG_WARNING: True}


async def test_what_was_ignored_is_saved(hass: HomeAssistant, porch, pass_hours, hass_storage):
    await unplug(hass, PLUG_A)
    await pass_hours(24)
    await ignore(hass, PLUG_WARNING)
    await pass_hours(1)
    offline_watch(hass).plugs.ignored = set()
    await offline_watch(hass).load()
    assert offline_watch(hass).plugs.ignored == {PLUG_A}


async def test_disabling_or_removing_roleplug_leaves_no_warnings(hass: HomeAssistant, porch, pass_hours):
    await unplug(hass, PLUG_A)
    await pass_hours(24)
    entry_id = roleplug_entry(hass).entry_id
    await hass.config_entries.async_set_disabled_by(entry_id, ConfigEntryDisabler.USER)
    assert warnings(hass) == {}
    await hass.config_entries.async_set_disabled_by(entry_id, None)
    await hass.async_block_till_done()
    await pass_hours(24)
    assert warnings(hass) == {PLUG_WARNING: False}
    await hass.config_entries.async_remove(entry_id)
    assert warnings(hass) == {}


async def test_each_switch_says_how_long(hass: HomeAssistant, porch, pass_hours):
    await change_switch(hass, porch, **{WARN_OFFLINE_AFTER: "1"})
    await unplug(hass, PLUG_A)
    await pass_hours(1)
    assert warnings(hass) == {PLUG_WARNING: False}
    issue = issue_registry.async_get(hass).async_get_issue(DOMAIN, PLUG_WARNING)
    assert issue.translation_placeholders["time"] == "1 hour"
    await change_switch(hass, porch, **{WARN_OFFLINE_AFTER: NEVER})
    assert warnings(hass) == {}
    await pass_hours(48)
    assert warnings(hass) == {}


async def test_ignoring_is_forgotten_for_good_once_it_is_out_of_service(hass: HomeAssistant, porch, pass_hours):
    """Also in the file, or a restart would bring it back."""
    await unplug(hass, PLUG_A)
    await pass_hours(24)
    await ignore(hass, PLUG_WARNING)
    await pass_hours(1)
    await press(hass, TURN_OFF, PORCH_IN_SERVICE)
    await pass_hours(1)
    await offline_watch(hass).load()
    assert offline_watch(hass).plugs.ignored == set()


async def test_a_warning_names_the_plug(hass: HomeAssistant, porch, pass_hours):
    hass.states.async_set(PLUG_A, "unavailable", {"friendly_name": "Porch plug"})
    await hass.async_block_till_done()
    await pass_hours(24)
    assert words_in(hass, PLUG_WARNING)["name"] == "Porch plug"


async def test_a_hubs_warning_names_the_hub_and_every_switch(hass: HomeAssistant, pass_hours):
    await async_get_integration(hass, "shelly")
    hub = StripWithChildDevices(hass, "shelly")
    for name in ("Garden", "Porch", "Shed"):
        plug = hub.add("switch", f"{name.lower()}_plug")
        await unplug(hass, plug)
        await create_switch(hass, name, [plug])
    await pass_hours(24)
    words = words_in(hass, "integration_offline_shelly")
    assert (words["name"], words["count"], words["switches"]) == ("Shelly", "3", "Garden, Porch, and Shed")


async def test_repairs_of_other_integrations_are_left_alone(hass: HomeAssistant, porch, pass_hours):
    issue_registry.async_create_issue(
        hass, "other", "theirs", is_fixable=False, severity=issue_registry.IssueSeverity.WARNING, translation_key="theirs"
    )
    await unplug(hass, PLUG_A)
    await pass_hours(24)
    await set_plug(hass, PLUG_A, ON)
    assert issue_registry.async_get(hass).async_get_issue("other", "theirs")


async def test_a_change_to_a_switch_leaves_no_old_listener_behind(hass: HomeAssistant, porch):
    event = issue_registry.EVENT_REPAIRS_ISSUE_REGISTRY_UPDATED
    before = hass.bus.async_listeners()[event]
    await change_switch(hass, porch, icon="mdi:lamp")
    assert hass.bus.async_listeners()[event] == before
