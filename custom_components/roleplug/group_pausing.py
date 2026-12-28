"""Pausing a group: whose Automatic schedule is on, and why not.  (pure: no Home Assistant imports)

WHAT THIS DOES
    Pausing "Christmas" pauses the switches in it, unless its saved answer says otherwise.
    Each switch keeps its own setting underneath, so it comes back the way it was.
    A switch turned back on while its group is paused runs on its own. The next time the
    group is paused, it's paused with the rest, unless the group's saved answer says to
    leave such switches running.
READS
    Which switches are in which, and each one's Schedule.
WRITES
    turn_on and turn_off change the Schedules they're given. The rest only returns answers.
"""

from copy import deepcopy
from dataclasses import dataclass, field

Members = dict[str, list[str]]
"""{switch id: ids of the switches directly in it}"""
Schedules = dict[str, "Schedule"]


@dataclass
class Schedule:
    on_itself: bool = True
    """Its own setting, whatever its groups do."""
    runs_despite: set[str] = field(default_factory=set)
    """Groups it was turned back on under. Kept after they're unpaused, to ask next time."""
    pause_switches: bool | None = None
    """For a group. Pause the switches in it too? None: never answered, which means yes."""
    pause_exceptions: bool | None = None
    """For a group. Also the ones running on their own? None: never answered, which means yes."""


@dataclass(frozen=True)
class WhoIsPaused:
    members: Members
    schedules: Schedules
    paused_by: dict[str, list[str]]
    """The groups directly above that are pausing each switch right now."""

    def is_on(self, switch_id: str) -> bool:
        return self.schedules[switch_id].on_itself and not self.paused_by[switch_id]

    def is_pausing_its_switches(self, switch_id: str) -> bool:
        return not self.is_on(switch_id) and self.schedules[switch_id].pause_switches is not False

    def running_on_their_own(self, group: str) -> list[str]:
        if not self.is_pausing_its_switches(group):
            return []
        return [
            inside
            for inside in self.members[group]
            if inside != group and group in self.schedules[inside].runs_despite and self.is_on(inside)
        ]

    def running_although_paused(self, switch_id: str) -> list[str]:
        return [group for group in self.members if switch_id in self.running_on_their_own(group)]


@dataclass(frozen=True)
class Question:
    would_pause: list[str]
    on_their_own: list[str]
    """Would be paused too, but were turned back on by hand the last time."""


def work_out(members: Members, schedules: Schedules) -> WhoIsPaused:
    """Goes down from every paused group until nothing changes. Each step only ever adds a
    pause, so it ends even if a group contains itself."""
    paused_by: dict[str, list[str]] = {switch_id: [] for switch_id in schedules}
    answer = WhoIsPaused(members, schedules, paused_by)
    changed = True
    while changed:
        changed = False
        for group, inside in members.items():
            if not inside or not answer.is_pausing_its_switches(group):
                continue
            for switch_id in inside:
                if switch_id == group or group in paused_by[switch_id] or group in schedules[switch_id].runs_despite:
                    continue
                paused_by[switch_id].append(group)
                changed = True
    return answer


def turn_on(members: Members, schedules: Schedules, switch_id: str) -> None:
    """Never refused: if a group is pausing it, it runs on its own."""
    pausing = work_out(members, schedules).paused_by[switch_id]
    schedules[switch_id].on_itself = True
    schedules[switch_id].runs_despite.update(pausing)


def turn_off(members: Members, schedules: Schedules, switch_id: str) -> None:
    before = work_out(members, schedules)
    were_on = {each for each in schedules if before.is_on(each)}
    schedules[switch_id].on_itself = False
    schedules[switch_id].runs_despite.clear()
    if schedules[switch_id].pause_exceptions is False:
        return
    # A group inside may be paused by this too, which ends the exceptions under that one as well.
    dealt_with: set[str] = set()
    while True:
        now = work_out(members, schedules)
        just_paused = {each for each in were_on - dealt_with if not now.is_on(each)}
        if not just_paused:
            return
        for schedule in schedules.values():
            schedule.runs_despite -= just_paused
        dealt_with |= just_paused


def question_before_pausing(members: Members, schedules: Schedules, group: str) -> Question:
    """Who would be paused with the group, worked out by trying it on a copy."""

    def paused_if(pause_exceptions: bool) -> set[str]:
        trial = deepcopy(schedules)
        trial[group].pause_switches = True
        trial[group].pause_exceptions = pause_exceptions
        turn_off(members, trial, group)
        after = work_out(members, trial)
        return {each for each in schedules if before.is_on(each) and not after.is_on(each)} - {group}

    before = work_out(members, schedules)
    without_exceptions, with_exceptions = paused_if(False), paused_if(True)
    nearest_first = everyone_below(members, group)
    return Question(
        would_pause=[each for each in nearest_first if each in without_exceptions],
        on_their_own=[each for each in nearest_first if each in with_exceptions - without_exceptions],
    )


def everyone_below(members: Members, group: str) -> list[str]:
    found: list[str] = []
    level = [group]
    while level:
        level = [inside for each in level for inside in members[each] if inside not in found and inside != group]
        level = list(dict.fromkeys(level))
        found.extend(level)
    return found
