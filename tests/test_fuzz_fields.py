"""Fuzz tests for every field: whatever is filled in is saved as meant, or refused with a reason.

Hypothesis makes up what someone fills in, on RolePlug's page (the message it sends) and in Home
Assistant's own Add and Edit forms. Each time:
    saved     exactly what was filled in, and the switch still works
    refused   nothing changed, and the reason belongs to a field and has a text in strings.json
A new field fails the first test until it says here what to try in it. What happens in the page's own
boxes, before anything is sent, is in tests/page/fields-tests.js.
"""

import random
import re
from datetime import date
from pathlib import Path
from typing import Any

import probatio as vol
import pytest
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType, InvalidData
from homeassistant.helpers import entity_registry
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as made_up

from custom_components.roleplug import form_sections, settings_keys
from custom_components.roleplug.form_sections import (
    basics_section,
    extras_section,
    offline_section,
    plugs_section,
    season_section,
    virtual_switches_section,
)
from custom_components.roleplug.panel_api import (
    ADD_SWITCH,
    CHANGE_ENTITY_IDS,
    CHANGED_SETTINGS,
    NEW_SWITCH_SETTINGS,
    UPDATE_SWITCH,
)
from custom_components.roleplug.season_dates import month_and_day
from custom_components.roleplug.settings_keys import (
    AREA,
    HIGHEST_RUNNING_ABOVE_WATTS,
    HIGHEST_RUNNING_FOR_SECONDS,
    HIGHEST_STOPPED_FOR_SECONDS,
    ICON,
    IN_SERVICE_BY_DATE,
    IN_SERVICE_FROM,
    IN_SERVICE_UNTIL,
    NAME,
    PLUGS,
    POWER_SENSORS,
    RUNNING_ABOVE_WATTS,
    RUNNING_FOR_SECONDS,
    SCHEDULE_SWITCH,
    SHOW_AS,
    SHOW_AS_CHOICES,
    SHOW_AS_SWITCH,
    SHOWS_ON_WHEN,
    SHOWS_ON_WHEN_ANY_PLUG_IS_ON,
    SHOWS_ON_WHEN_CHOICES,
    STOPPED_FOR_SECONDS,
    TRACK_ENERGY,
    TRACK_RUNNING,
    VIRTUAL_SWITCHES,
    WARN_OFFLINE_AFTER,
    WARN_OFFLINE_CHOICES,
)
from custom_components.roleplug.setup_checks import as_compared
from custom_components.roleplug.shared_texts import shared_texts

from . import roleplug_setup
from .fake_plugs import PLUG_A, PLUG_B, add_fake_plugs
from .fake_plugs import POWER_SENSOR as FAKE_POWER_SENSOR
from .roleplug_setup import (
    answer,
    create_switch,
    open_section,
    remove_switch,
    roleplug_entry,
    settings_of,
    start_adding,
    title_of,
)
from .test_panel import start_web_server

PAGE = Path(form_sections.__file__).parent / "panel" / "add-switch.js"
EXAMPLES = 150
"""Per test. Each one saves and restarts a switch, so fewer than in test_fuzz_logic.py."""
always = settings(
    max_examples=EXAMPLES, deadline=None,
    suppress_health_check=[HealthCheck.function_scoped_fixture, HealthCheck.too_slow],  # one Home Assistant for all examples is fine
)

PUMP, CAFE = "Pump", "Café"
CAFE_TYPED_OTHERWISE = "Cafe\u0301"  # the accent as a character of its own: looks the same
YEAR = 2028
AT_ONCE = 3
"""Fields in one change. With many more, one of them is nearly always refused, and the others never get saved."""
JUST_TOO_MUCH = 1
WAY_TOO_MUCH = 1e9

# ── What to try in each field ─────────────────────────────────────────────
words = made_up.text(max_size=300)
awkward_names = made_up.sampled_from(["", "  ", "\u200b", "🎄", "圣诞灯", "{name}", "{{ x }}", "<b>x</b>", "..", "a\nb", " Pump ", "CAFÉ", CAFE_TYPED_OTHERWISE, "x" * 5000])
name = awkward_names | words
icon = made_up.sampled_from(["", "mdi:pump", "pump", "mdi:", ":pump", "mdi: pump", "a:b:c", "mdi:pump "]) | words
entity_ids = made_up.lists(made_up.sampled_from([PLUG_A, PLUG_B, "switch.gone"]), unique=True)
month_day = made_up.dates(date(YEAR, 1, 1), date(YEAR, 12, 31)).map(lambda day: day.isoformat()[5:])
day = month_day | made_up.sampled_from(["", "02-30", "13-01", "00-00", "2028-12-01"]) | words


def number_up_to(highest: int):
    return (
        made_up.integers(0, highest) | made_up.floats(0, highest)
        | made_up.sampled_from([-1, -0.1, highest, highest + JUST_TOO_MUCH, WAY_TOO_MUCH, "", " ", "abc", "5", None])
    )


TRY_IN = {
    NAME: name,
    SHOW_AS: made_up.sampled_from([*SHOW_AS_CHOICES, "fan"]),
    AREA: made_up.sampled_from(["", "gone"]),
    ICON: icon,
    PLUGS: entity_ids,
    VIRTUAL_SWITCHES: made_up.lists(made_up.sampled_from(["gone"]), unique=True),
    SHOWS_ON_WHEN: made_up.sampled_from([*SHOWS_ON_WHEN_CHOICES, "never"]),
    POWER_SENSORS: made_up.lists(made_up.sampled_from([FAKE_POWER_SENSOR, "sensor.gone"]), unique=True),
    TRACK_RUNNING: made_up.booleans(),
    TRACK_ENERGY: made_up.booleans(),
    RUNNING_ABOVE_WATTS: number_up_to(HIGHEST_RUNNING_ABOVE_WATTS),
    RUNNING_FOR_SECONDS: number_up_to(HIGHEST_RUNNING_FOR_SECONDS),
    STOPPED_FOR_SECONDS: number_up_to(HIGHEST_STOPPED_FOR_SECONDS),
    SCHEDULE_SWITCH: made_up.booleans(),
    WARN_OFFLINE_AFTER: made_up.sampled_from([*WARN_OFFLINE_CHOICES, "2"]),
    IN_SERVICE_FROM: day,
    IN_SERVICE_UNTIL: day,
    IN_SERVICE_BY_DATE: made_up.booleans(),
}
NUMBERS = (RUNNING_ABOVE_WATTS, RUNNING_FOR_SECONDS, STOPPED_FOR_SECONDS)
DATES = (IN_SERVICE_FROM, IN_SERVICE_UNTIL)
ONLY_IN_THE_FORMS = {IN_SERVICE_BY_DATE}
FORM_SECTIONS = {
    "basics_section": basics_section(can_choose_show_as=True),
    "plugs_section": plugs_section([]),
    "power_section": extras_section(),  # with the schedule switch
    "schedule_switch_section": extras_section(),
    "extras_section": extras_section(),
    "season_section": season_section(),
    "offline_section": offline_section(),
    "virtual_switches_section": virtual_switches_section({}),
}
CHOOSES_A_FIX = {"shared_plugs_section", "how_to_fix_it_field"}
"""Buttons that do something now, rather than a setting that's kept."""


def fields_of(schema: vol.Schema) -> set[str]:
    return {field.schema for field in schema.schema}


CHANGE = made_up.sets(made_up.sampled_from(sorted(fields_of(CHANGED_SETTINGS))), min_size=1, max_size=AT_ONCE).flatmap(
    lambda keys: made_up.fixed_dictionaries({key: TRY_IN[key] for key in sorted(keys)})
)
"""A few fields filled in, as the page sends them."""


def new_ids_each_time() -> None:
    """Hypothesis makes chance repeat itself for every example, and Home Assistant's ids with it. This undoes that."""
    random.seed()


# ── The rules ─────────────────────────────────────────────────────────────
def assert_saved_as_meant(saved: dict[str, Any], filled_in: dict[str, Any]) -> None:
    for key, typed in filled_in.items():
        if key == NAME:
            assert saved[NAME] == typed.strip()
        elif key == VIRTUAL_SWITCHES:
            assert saved[key] == [], "a switch that's gone can't be assigned"
        elif key in NUMBERS:
            assert saved[key] == float(typed)
        elif not typed and key not in (TRACK_RUNNING, TRACK_ENERGY, SCHEDULE_SWITCH, PLUGS):
            assert key not in saved, "left empty, so there's nothing to keep"
        elif key in DATES:
            assert month_and_day(saved[key]) == month_and_day(typed) is not None
        else:
            assert saved[key] == typed


def assert_works(hass: HomeAssistant, switch_id: str) -> None:
    """Every entity of the switch is there, and the name is one of its own."""
    registered = [each for each in entity_registry.async_get(hass).entities.values() if each.config_subentry_id == switch_id]
    assert registered
    assert all(hass.states.get(each.entity_id) for each in registered)
    names = [as_compared(each.data[NAME]) for each in roleplug_entry(hass).subentries.values()]
    assert len(names) == len(set(names))


async def assert_explained(hass: HomeAssistant, problems: dict[str, str]) -> None:
    texts = await shared_texts(hass, "en")
    for field, problem in problems.items():
        assert field in TRY_IN
        assert f"error.{problem}" in texts


@pytest.fixture
async def house(hass: HomeAssistant) -> str:
    """Café, and the Pump to change. Returns the Pump's id."""
    await start_web_server(hass)
    await add_fake_plugs(hass, PLUG_A, PLUG_B)
    await create_switch(hass, CAFE, [])
    return await create_switch(hass, PUMP, [])


@pytest.fixture(autouse=True)
def names_may_have_braces(monkeypatch):
    """The form helpers take a { in a text for one that wasn't filled in. Here a switch can be named "{name}"."""

    async def as_it_is(_hass, result):
        return result

    monkeypatch.setattr(roleplug_setup, "nothing_unfilled", as_it_is)


@pytest.fixture
async def client(hass: HomeAssistant, hass_ws_client, house):
    """The page's connection to Home Assistant."""
    return await hass_ws_client(hass)


# ── No field left out ─────────────────────────────────────────────────────
def test_every_field_is_tried():
    what_to_do = "Say in TRY_IN what to try in"
    assert fields_of(NEW_SWITCH_SETTINGS) == TRY_IN.keys() - ONLY_IN_THE_FORMS, f"{what_to_do} a new field on the page"
    in_forms = set().union(*(fields_of(section) for section in FORM_SECTIONS.values()))
    assert in_forms == TRY_IN.keys(), f"{what_to_do} a new field in a form"
    sections = {each for each in vars(form_sections) if each.endswith(("_section", "_field"))}
    assert sections == FORM_SECTIONS.keys() | CHOOSES_A_FIX, "Add the new section to FORM_SECTIONS"


def test_the_pages_number_boxes_have_the_same_limits():
    limits = {found[1]: int(found[2]) for found in re.finditer(r'id: "(\w+)", highest: (\d+)', PAGE.read_text(encoding="utf-8"))}
    assert limits == {"watts": HIGHEST_RUNNING_ABOVE_WATTS, "seconds": HIGHEST_RUNNING_FOR_SECONDS, "stopped": HIGHEST_STOPPED_FOR_SECONDS}
    lowest = (settings_keys.LOWEST_RUNNING_ABOVE_WATTS, settings_keys.LOWEST_RUNNING_FOR_SECONDS, settings_keys.LOWEST_STOPPED_FOR_SECONDS)
    assert set(lowest) == {0}


# ── The page ──────────────────────────────────────────────────────────────
@always
@given(changes=CHANGE)
async def test_page_changes_are_saved_as_meant_or_refused(hass: HomeAssistant, client, house, changes):
    new_ids_each_time()
    before = settings_of(hass, house)
    try:
        CHANGED_SETTINGS(changes)
    except vol.Invalid:
        return  # Home Assistant refuses it before RolePlug sees it, and logs that as an error
    await client.send_json_auto_id({"type": UPDATE_SWITCH, "switch_id": house, "settings": changes})
    reply = await client.receive_json()
    await hass.async_block_till_done()
    assert reply["success"], reply
    if "problems" in reply["result"]:
        await assert_explained(hass, reply["result"]["problems"])
        assert settings_of(hass, house) == before
    else:
        assert_saved_as_meant(settings_of(hass, house), changes)
    assert_works(hass, house)


@always
@given(typed_name=name, others=CHANGE)
async def test_page_adds_it_as_meant_or_refuses(hass: HomeAssistant, client, house, typed_name, others):
    new_ids_each_time()
    every_time = {SHOW_AS: SHOW_AS_SWITCH, SHOWS_ON_WHEN: SHOWS_ON_WHEN_ANY_PLUG_IS_ON, TRACK_RUNNING: False, TRACK_ENERGY: False, SCHEDULE_SWITCH: False}
    filled_in = {**every_time, **others, NAME: typed_name}
    before = set(roleplug_entry(hass).subentries)
    try:
        NEW_SWITCH_SETTINGS(filled_in)
    except vol.Invalid:
        return
    await client.send_json_auto_id({"type": ADD_SWITCH, "settings": filled_in})
    reply = await client.receive_json()
    await hass.async_block_till_done()
    assert reply["success"], reply
    if "problems" in reply["result"]:
        await assert_explained(hass, reply["result"]["problems"])
        assert set(roleplug_entry(hass).subentries) == before
        return
    added = reply["result"]["switch_id"]
    assert_saved_as_meant(settings_of(hass, added), filled_in)
    assert_works(hass, added)
    await remove_switch(hass, added)


@always
@given(chosen=made_up.from_regex(r"[a-z0-9_]{0,12}", fullmatch=True) | made_up.sampled_from(["cafe", "x" * 248, "x" * 249, "x" * 300, "a.b"]) | words)
async def test_a_typed_entity_id_is_used_or_refused(hass: HomeAssistant, client, house, chosen):
    new_ids_each_time()
    registry = entity_registry.async_get(hass)

    def entity_ids_now() -> set[str]:
        return {each.entity_id for each in registry.entities.values() if each.config_subentry_id == house}

    before = entity_ids_now()
    await client.send_json_auto_id({"type": CHANGE_ENTITY_IDS, "switch_id": house, "chosen": chosen})
    reply = await client.receive_json()
    await hass.async_block_till_done()
    assert reply["success"], reply
    if "problem" in reply["result"]:
        assert reply["result"]["problem"] in ("not_valid", "taken", "too_long")
        assert entity_ids_now() == before
    else:
        assert f"switch.{chosen}" in entity_ids_now()
    assert_works(hass, house)


# ── Home Assistant's own forms ────────────────────────────────────────────
def in_form(*required: str, optional: tuple[str, ...] = ()):
    return made_up.fixed_dictionaries({key: TRY_IN[key] for key in required}, optional={key: TRY_IN[key] for key in optional})


any_date = made_up.dates(date(YEAR, 1, 1), date(YEAR, 12, 31)).map(date.isoformat) | made_up.sampled_from(["", "2028-02-30", "12-01", "20281201", "soon"])
IN_SECTION = {
    "basics": in_form(NAME, optional=(ICON,)),
    "power": in_form(TRACK_RUNNING, TRACK_ENERGY, *NUMBERS, optional=(POWER_SENSORS,)),
    "season": made_up.fixed_dictionaries({IN_SERVICE_BY_DATE: made_up.booleans()}, optional=dict.fromkeys(DATES, any_date)),
}


def as_saved(filled_in: dict[str, Any]) -> dict[str, Any]:
    """What the form's answers mean: only the month and day of a date, and none when it isn't by date."""
    meant = dict(filled_in)
    if IN_SERVICE_BY_DATE in meant:
        by_date = meant.pop(IN_SERVICE_BY_DATE)
        meant = {key: meant.get(key, "")[len("2028-"):] if by_date else "" for key in DATES}
    return meant


async def fill_in(hass: HomeAssistant, result, filled_in: dict[str, Any]):
    """The next step, or None if Home Assistant refuses it: then it says so beside the field."""
    try:
        result = await answer(hass, result, filled_in)
    except InvalidData as refused:
        assert refused.schema_errors.keys() <= TRY_IN.keys()
        hass.config_entries.subentries.async_abort(result["flow_id"])
        return None
    await hass.async_block_till_done()
    return result


@pytest.mark.parametrize("section", IN_SECTION)
@always
@given(data=made_up.data())
async def test_edit_form_saves_it_as_meant_or_refuses(hass: HomeAssistant, house, section, data):
    new_ids_each_time()
    filled_in = data.draw(IN_SECTION[section])
    before = settings_of(hass, house)
    result = await fill_in(hass, await open_section(hass, house, section), dict(filled_in))
    if result is not None and result["type"] is FlowResultType.ABORT:
        assert_saved_as_meant(settings_of(hass, house), as_saved(filled_in))
        assert title_of(hass, house) == settings_of(hass, house)[NAME]
    else:
        assert settings_of(hass, house) == before
    if result is not None and result["type"] is FlowResultType.FORM:
        assert result["errors"]
        await assert_explained(hass, result["errors"])
        hass.config_entries.subentries.async_abort(result["flow_id"])
    assert_works(hass, house)


@always
@given(basics=IN_SECTION["basics"], power=IN_SECTION["power"])
async def test_add_form_adds_it_as_meant_or_refuses(hass: HomeAssistant, house, basics, power):
    new_ids_each_time()
    filled_in = {**basics, **power, SHOW_AS: SHOW_AS_SWITCH, SCHEDULE_SWITCH: False}
    before = set(roleplug_entry(hass).subentries)
    result = await start_adding(hass)
    steps = ({**basics, SHOW_AS: SHOW_AS_SWITCH}, {SHOWS_ON_WHEN: SHOWS_ON_WHEN_ANY_PLUG_IS_ON}, {**power, SCHEDULE_SWITCH: False})
    for step in steps:
        result = await fill_in(hass, result, step)
        if result is None or result.get("errors"):
            break
    added = set(roleplug_entry(hass).subentries) - before
    if result is not None and result["type"] is FlowResultType.CREATE_ENTRY:
        (switch_id,) = added
        assert_saved_as_meant(settings_of(hass, switch_id), filled_in)
        assert_works(hass, switch_id)
        await remove_switch(hass, switch_id)
        return
    assert not added
    if result is not None:
        await assert_explained(hass, result["errors"])
        hass.config_entries.subentries.async_abort(result["flow_id"])
