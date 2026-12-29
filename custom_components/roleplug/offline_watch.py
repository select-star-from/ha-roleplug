"""Warn in Home Assistant's Repairs when a plug has been offline for too long.

WHAT THIS DOES
    Looks again whenever a plug's state or In service changes, and when the next plug's time is up.
    offline_plugs.py decides what to warn about. The warnings appear under Settings > Repairs, and
    go away by themselves when there's no reason for them any more.
    Someone pressing Ignore there is remembered, as Home Assistant forgets it once a warning goes away.
    After a restart the time starts again: plugs may take a while to load.
READS
    The running switches, their plugs' states, the entity registry.
WRITES
    RolePlug's own warnings in the issue registry, and the ignored plugs in .storage.
"""

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.core import CoreState, Event, HomeAssistant, callback
from homeassistant.helpers import entity_registry, issue_registry
from homeassistant.helpers.event import async_track_point_in_utc_time
from homeassistant.helpers.start import async_at_started
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util
from homeassistant.util.hass_dict import HassKey

from .offline_plugs import (
    INTEGRATION_OFFLINE,
    PLUG_OFFLINE,
    OfflinePlugs,
    Warning,
    wait_of,
)
from .other_virtual_switches import running_switches
from .plug_details import name_of_integration
from .plug_tracking import read_state_now
from .real_plugs import plugs_to_switch
from .settings_keys import DOMAIN, WARN_OFFLINE_AFTER

STORE_KEY = f"{DOMAIN}.ignored_offline_plugs"
STORE_VERSION = 1
SAVE_DELAY_SECONDS = 1
OUR_WARNINGS = (PLUG_OFFLINE, INTEGRATION_OFFLINE)
IGNORED_OR_NOT = "update"
"""What Home Assistant calls the change when someone presses Ignore."""


SECONDS_PER_HOUR = 3600
ONE_HOUR = 1


@dataclass
class PlugInUse:
    wait: timedelta
    """The shortest, if several of its virtual switches are in service."""
    names: list[str] = field(default_factory=list)
    """Of those virtual switches."""


def in_hours(wait: timedelta) -> str:
    hours = int(wait.total_seconds() // SECONDS_PER_HOUR)
    return "1 hour" if hours == ONE_HOUR else f"{hours} hours"


def names_in_words(names: list[str]) -> str:
    """ "Tree", "Tree and Porch Lights", "Tree, Porch Lights and Garden" """
    return " and ".join([part for part in (", ".join(names[:-1]), names[-1]) if part])


class OfflineWatch:
    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass
        self.store: Store[list[str]] = Store(hass, STORE_VERSION, STORE_KEY)
        self.plugs = OfflinePlugs()
        self.shown: dict[str, Warning] = {}
        self.watching = False
        """Not while RolePlug restarts after a change: its switches start one by one."""
        self._stop_waiting: Callable[[], None] | None = None

    async def load(self) -> None:
        self.plugs.ignored = set(await self.store.async_load() or [])

    def start(self) -> Callable[[], None]:
        """Once every switch knows whether it's in service. Returns a stop function."""
        self.watching = True
        stop_waiting_for_start = async_at_started(self.hass, self.look_again)
        stop_listening = self.hass.bus.async_listen(
            issue_registry.EVENT_REPAIRS_ISSUE_REGISTRY_UPDATED, self._warning_changed
        )

        def stop() -> None:
            self.watching = False
            stop_waiting_for_start()
            stop_listening()
            self._stop_timer()

        return stop

    @callback
    def look_again(self, _now: HomeAssistant | datetime | None = None) -> None:
        if not self.watching or self.hass.state is not CoreState.running:
            return
        now = dt_util.utcnow()
        used_by = self._plugs_in_service()
        ignored_before = set(self.plugs.ignored)
        self.plugs.look({plug: use.wait for plug, use in used_by.items()}, {plug for plug in used_by if self._is_offline(plug)}, now)
        if self.plugs.ignored != ignored_before:
            self._save()
        registry = entity_registry.async_get(self.hass)
        integration_of = {
            plug: registered.platform if (registered := registry.async_get(plug)) else None for plug in used_by
        }
        self._show(self.plugs.warnings(integration_of, now), used_by)
        self._stop_timer()
        if due := self.plugs.next_due(now):
            self._stop_waiting = async_track_point_in_utc_time(self.hass, self.look_again, due)

    def _plugs_in_service(self) -> dict[str, PlugInUse]:
        """The plugs assigned to a virtual switch that's in service and wants to be warned."""
        used_by: dict[str, PlugInUse] = {}
        for running in running_switches(self.hass).values():
            wait = wait_of(running.settings[WARN_OFFLINE_AFTER])
            if not running.in_service or wait is None:
                continue
            for plug in plugs_to_switch(self.hass, running.plugs).real_plugs:
                use = used_by.setdefault(plug, PlugInUse(wait))
                use.wait = min(use.wait, wait)
                use.names.append(running.name)
        return used_by

    def _is_offline(self, plug: str) -> bool:
        """Not "unknown": some plugs say that until they're first switched."""
        return read_state_now(self.hass, plug) in (None, STATE_UNAVAILABLE)

    # ── The warnings ──────────────────────────────────────────────────────
    def _show(self, warnings: list[Warning], used_by: dict[str, PlugInUse]) -> None:
        self.shown = {warning.issue_id: warning for warning in warnings}
        self._take_away(except_these=set(self.shown))
        for warning in warnings:
            names = sorted({name for plug in warning.plugs for name in used_by[plug].names})
            issue_registry.async_create_issue(
                self.hass,
                DOMAIN,
                warning.issue_id,
                is_fixable=False,
                severity=issue_registry.IssueSeverity.WARNING,
                translation_key=warning.kind,
                translation_placeholders={
                    "name": self._name_of(warning),
                    "count": str(len(warning.plugs)),
                    "time": in_hours(used_by[warning.plugs[0]].wait),
                    "switches": names_in_words(names),
                },
            )
            if warning.ignored:
                issue_registry.async_ignore_issue(self.hass, DOMAIN, warning.issue_id, True)

    def _take_away(self, except_these: set[str]) -> None:
        for domain, issue_id in list(issue_registry.async_get(self.hass).issues):
            if domain == DOMAIN and issue_id.startswith(OUR_WARNINGS) and issue_id not in except_these:
                issue_registry.async_delete_issue(self.hass, DOMAIN, issue_id)

    def _name_of(self, warning: Warning) -> str:
        if warning.kind == INTEGRATION_OFFLINE:
            return name_of_integration(self.hass, warning.about) or warning.about
        state = self.hass.states.get(warning.about)
        return state.name if state else warning.about

    @callback
    def _warning_changed(self, event: Event[issue_registry.EventIssueRegistryUpdatedData]) -> None:
        """Someone pressed Ignore, or took it back. (Or its text changed, which makes no difference here.)"""
        warning = self.shown.get(event.data["issue_id"])
        if event.data["domain"] != DOMAIN or event.data["action"] != IGNORED_OR_NOT or not warning:
            return
        issue = issue_registry.async_get(self.hass).async_get_issue(DOMAIN, warning.issue_id)
        if issue is None:
            return
        ignored = self.plugs.ignored
        now_ignored = ignored | set(warning.plugs) if issue.dismissed_version else ignored - set(warning.plugs)
        if now_ignored != ignored:
            self.plugs.ignored = now_ignored
            self._save()
            self.look_again()

    # ── Housekeeping ──────────────────────────────────────────────────────
    def _save(self) -> None:
        self.store.async_delay_save(lambda: sorted(self.plugs.ignored), SAVE_DELAY_SECONDS)

    def _stop_timer(self) -> None:
        if self._stop_waiting:
            self._stop_waiting()
            self._stop_waiting = None

    def clear(self) -> None:
        """RolePlug was disabled: nothing is watched any more."""
        self.plugs.offline_since = {}
        self.shown = {}
        self._take_away(except_these=set())

    async def forget(self) -> None:
        """RolePlug was removed: delete its file too."""
        self.clear()
        self.plugs = OfflinePlugs()
        await self.store.async_remove()


OFFLINE_WATCH: HassKey[OfflineWatch] = HassKey(f"{DOMAIN}_offline_watch")


async def load_offline_watch(hass: HomeAssistant) -> None:
    hass.data[OFFLINE_WATCH] = OfflineWatch(hass)
    await hass.data[OFFLINE_WATCH].load()


def offline_watch(hass: HomeAssistant) -> OfflineWatch:
    return hass.data[OFFLINE_WATCH]
