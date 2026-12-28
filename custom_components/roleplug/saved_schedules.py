"""Each virtual switch's Automatic schedule: remembered across restarts, and paused by its groups.

WHAT THIS DOES
    Holds every switch's own setting and each group's saved answers, and works out who is
    paused (group_pausing.py) when something changes. Reading the answer is then instant.
    The own setting is saved here because Home Assistant only saves what a switch shows: off
    could mean paused itself, or paused by its group.
    A virtual switch inside a Home Assistant group counts as being in the switch that group
    is assigned to.
READS
    RolePlug's own storage file, the running switches, Home Assistant groups.
WRITES
    RolePlug's own storage file (.storage/roleplug.schedules). Kept apart from RolePlug's
    settings, because changing those restarts every virtual switch.
"""

from typing import TYPE_CHECKING, Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store
from homeassistant.util.hass_dict import HassKey

from .group_members import members_of_group, virtual_switch_behind
from .group_pausing import (
    Members,
    Question,
    Schedule,
    WhoIsPaused,
    question_before_pausing,
    turn_off,
    turn_on,
    work_out,
)
from .look_inside import look_inside
from .other_virtual_switches import running_switches
from .settings_keys import DOMAIN, SCHEDULE_SWITCH

if TYPE_CHECKING:
    from .virtual_switch import VirtualSwitch

STORE_KEY = f"{DOMAIN}.schedules"
STORE_VERSION = 1
ON_ITSELF = "on_itself"
RUNS_DESPITE = "runs_despite"
PAUSE_SWITCHES = "pause_switches"
PAUSE_EXCEPTIONS = "pause_exceptions"


class SavedSchedules:
    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass
        self.store: Store[dict[str, dict[str, Any]]] = Store(hass, STORE_VERSION, STORE_KEY)
        self.schedules: dict[str, Schedule] = {}
        self.remembered: set[str] = set()
        """Switches whose own setting is known. Not yet: new, or from before this file existed."""
        self.now = WhoIsPaused({}, {}, {})

    # ── The storage file ──────────────────────────────────────────────────
    async def load(self) -> None:
        saved = await self.store.async_load() or {}
        self.schedules = {
            switch_id: Schedule(
                each[ON_ITSELF], set(each[RUNS_DESPITE]), each[PAUSE_SWITCHES], each[PAUSE_EXCEPTIONS]
            )
            for switch_id, each in saved.items()
        }
        self.remembered = set(saved)

    async def save(self) -> None:
        await self.store.async_save(
            {
                switch_id: {
                    ON_ITSELF: schedule.on_itself,
                    RUNS_DESPITE: sorted(schedule.runs_despite),
                    PAUSE_SWITCHES: schedule.pause_switches,
                    PAUSE_EXCEPTIONS: schedule.pause_exceptions,
                }
                for switch_id, schedule in self.schedules.items()
                if switch_id in self.remembered
            }
        )

    async def forget(self) -> None:
        """RolePlug was removed: delete its file."""
        self.schedules, self.remembered = {}, set()
        await self.store.async_remove()

    # ── Starting ──────────────────────────────────────────────────────────
    async def start(self) -> None:
        """Once every switch is running, before their entities appear. A deleted switch is
        forgotten. One whose Automatic schedule was removed starts afresh, so it can't pause
        anything unseen, and is on if the Automatic schedule is ever added again."""
        running = running_switches(self.hass)
        kept = {
            switch_id: schedule if running[switch_id].settings[SCHEDULE_SWITCH] else Schedule()
            for switch_id, schedule in self.schedules.items()
            if switch_id in running
        }
        changed = kept != self.schedules
        self.schedules = kept
        self.remembered &= set(running)
        self.work_out_again()
        if changed:
            await self.save()

    async def restore(self, switch_id: str, was_on: bool) -> None:
        """What Home Assistant remembers, only used when this file doesn't know the switch yet."""
        if switch_id in self.remembered:
            return
        self.remembered.add(switch_id)
        self.schedules[switch_id].on_itself = was_on
        await self._changed()

    # ── Who is paused ─────────────────────────────────────────────────────
    def work_out_again(self) -> None:
        """Also called when a Home Assistant group turns out to have other members."""
        running = running_switches(self.hass)
        for switch_id in running:
            self.schedules.setdefault(switch_id, Schedule())
        members = {switch_id: self._switches_in(each, running) for switch_id, each in running.items()}
        self.now = work_out(members, {switch_id: self.schedules[switch_id] for switch_id in running})
        for each in running.values():
            each.refresh_entities()

    def _switches_in(self, virtual_switch: VirtualSwitch, running: Members) -> list[str]:
        def inside_of(entity_id: str) -> list[str] | None:
            return [] if virtual_switch_behind(self.hass, entity_id) else members_of_group(self.hass, entity_id)

        through_groups = [
            virtual_switch_behind(self.hass, entity_id)
            for entity_id in look_inside(virtual_switch.plugs, inside_of).looked_inside
        ]
        found = dict.fromkeys([*virtual_switch.virtual_switches, *through_groups])
        return [switch_id for switch_id in found if switch_id in running]

    def is_on(self, switch_id: str) -> bool:
        return switch_id not in self.now.schedules or self.now.is_on(switch_id)

    def question(self, switch_id: str) -> Question:
        return question_before_pausing(self.now.members, self.now.schedules, switch_id)

    # ── Turning on and off ────────────────────────────────────────────────
    async def turn_on(self, switch_id: str) -> None:
        turn_on(self.now.members, self.now.schedules, switch_id)
        await self._changed()

    async def turn_off(self, switch_id: str) -> None:
        turn_off(self.now.members, self.now.schedules, switch_id)
        await self._changed()

    async def answer_and_turn_off(self, switch_id: str, pause_switches: bool, pause_exceptions: bool | None) -> None:
        """pause_exceptions: None when it wasn't asked, so an earlier answer stays."""
        schedule = self.schedules[switch_id]
        schedule.pause_switches = pause_switches
        if pause_exceptions is not None:
            schedule.pause_exceptions = pause_exceptions
        await self.turn_off(switch_id)

    async def _changed(self) -> None:
        self.work_out_again()
        await self.save()


SAVED_SCHEDULES: HassKey[SavedSchedules] = HassKey(f"{DOMAIN}_schedules")


async def load_saved_schedules(hass: HomeAssistant) -> None:
    hass.data[SAVED_SCHEDULES] = SavedSchedules(hass)
    await hass.data[SAVED_SCHEDULES].load()


def saved_schedules(hass: HomeAssistant) -> SavedSchedules:
    return hass.data[SAVED_SCHEDULES]
