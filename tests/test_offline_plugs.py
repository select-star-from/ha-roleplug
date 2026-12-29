"""Behaviour tests for offline_plugs.py: when to warn, and when to stay quiet."""

from datetime import UTC, datetime, timedelta

from custom_components.roleplug.offline_plugs import (
    INTEGRATION_OFFLINE,
    PLUG_OFFLINE,
    OfflinePlugs,
    wait_of,
)

NOON = datetime(2026, 12, 1, 12, tzinfo=UTC)
A_DAY, AN_HOUR = timedelta(days=1), timedelta(hours=1)
A, B, C = "switch.a", "switch.b", "switch.c"
ZIGBEE_AND_WIFI = {A: "zha", B: "zha", C: "tplink"}
ALL = dict.fromkeys(ZIGBEE_AND_WIFI, A_DAY)


def warned_about(plugs: OfflinePlugs, now: datetime, integration_of: dict | None = None) -> list[tuple]:
    return [(each.kind, each.about, each.ignored) for each in plugs.warnings(integration_of or ZIGBEE_AND_WIFI, now)]


def test_only_after_all_of_its_time():
    plugs = OfflinePlugs()
    plugs.look(ALL, {A}, NOON)
    assert plugs.next_due(NOON) == NOON + A_DAY
    assert warned_about(plugs, NOON + A_DAY - AN_HOUR) == []
    assert warned_about(plugs, NOON + A_DAY) == [(PLUG_OFFLINE, A, False)]
    assert plugs.next_due(NOON + A_DAY) is None


def test_a_moment_online_starts_the_time_again():
    plugs = OfflinePlugs()
    plugs.look(ALL, {A}, NOON)
    plugs.look(ALL, set(), NOON + AN_HOUR)
    plugs.look(ALL, {A}, NOON + 2 * AN_HOUR)
    assert warned_about(plugs, NOON + A_DAY) == []


def test_every_plug_of_an_integration_is_one_warning():
    plugs = OfflinePlugs()
    plugs.look(ALL, set(ALL), NOON)
    later = NOON + A_DAY
    # One plug on its own is just a plug.
    assert warned_about(plugs, later) == [(INTEGRATION_OFFLINE, "zha", False), (PLUG_OFFLINE, C, False)]
    plugs.look(ALL, {A, C}, later)
    assert warned_about(plugs, later) == [(PLUG_OFFLINE, A, False), (PLUG_OFFLINE, C, False)]


def test_plugs_of_unknown_integrations_are_not_taken_together():
    plugs = OfflinePlugs()
    plugs.look({A: A_DAY, B: A_DAY}, {A, B}, NOON)
    assert len(warned_about(plugs, NOON + A_DAY, {A: None, B: None})) == 2


def test_an_ignored_plug_stays_ignored_until_it_is_out_of_service():
    plugs = OfflinePlugs(ignored={A})
    plugs.look(ALL, set(), NOON)  # back online
    plugs.look(ALL, {A}, NOON)
    assert warned_about(plugs, NOON + A_DAY) == [(PLUG_OFFLINE, A, True)]
    plugs.look({B: A_DAY, C: A_DAY}, set(), NOON + A_DAY)  # out of service
    plugs.look(ALL, {A}, NOON + A_DAY)  # and back in
    assert warned_about(plugs, NOON + A_DAY) == []
    assert warned_about(plugs, NOON + 2 * A_DAY) == [(PLUG_OFFLINE, A, False)]


def test_an_ignored_plug_does_not_count_towards_its_integration():
    plugs = OfflinePlugs(ignored={A})
    plugs.look(ALL, {A, B}, NOON)
    assert warned_about(plugs, NOON + A_DAY) == [(PLUG_OFFLINE, A, True), (PLUG_OFFLINE, B, False)]


def test_each_plug_has_its_own_time():
    plugs = OfflinePlugs()
    plugs.look({A: wait_of("1"), C: wait_of("24")}, {A, C}, NOON)
    assert plugs.next_due(NOON) == NOON + AN_HOUR
    assert warned_about(plugs, NOON + AN_HOUR) == [(PLUG_OFFLINE, A, False)]
    assert plugs.next_due(NOON + AN_HOUR) == NOON + A_DAY
    assert wait_of("never") is None
