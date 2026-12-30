"""Suggest when something counts as running, from its power so far.  (pure: no Home Assistant imports)

WHAT THIS DOES
    suggest_running: the watts, and both numbers of seconds, for the "running" rule, with what
        the rule would have made of the same readings, so people can judge it for themselves.
        Watts: what it draws at rest and what it draws working have a gap between them, and the
            number goes in there. Working has gaps of its own, such as a washing machine heating
            or only tumbling, so the lower side of the gap has to be low enough to be resting.
            Without such a gap there's no suggestion.
        Stopped for: pauses while it works are short, and between two uses long. If they differ
            clearly, it's a bit more than the longest short one.
        Running for: the same, for brief spikes on their own and real runs.
    highest_watts: the readings in equal steps of time, for a graph.
    add_up_readings: several power sensors make one series, as in power_monitoring.py.
READS
    Watt readings with their times (seconds). Each holds until the next one.
WRITES
    Nothing. Returns answers.
"""

from collections import defaultdict
from dataclasses import dataclass
from itertools import pairwise
from math import ceil, log2, sqrt

from .power_monitoring import RunningRule, add_up_watts
from .settings_keys import DEFAULT_RUNNING_FOR_SECONDS, HIGHEST_RUNNING_ABOVE_WATTS

Reading = tuple[float, float | None]
"""(time, watts). No watts: no reading."""
Period = tuple[float, float]
"""(start, end)"""

NOT_ENOUGH_HISTORY = "not_enough_history"
NO_CLEAR_GAP = "no_clear_gap"

SHORTEST_HISTORY = 3600
"""Seconds with a reading. Less than an hour says little about when something is idle."""
SHORTEST_WORK = 60
"""Seconds of work, or of idling, in all of the history. Less may be a start-up spike."""
SHORTEST_STRETCH_OF_WORK = 10
"""Seconds. At least once it has to have worked for this long without a break."""

SMALL_WATTS = 5
"""Added before comparing watts as ratios: 300 is far from 3, but 3 isn't far from 0."""
STEPS_PER_DOUBLING = 8
"""How finely watts are told apart: about 9% per step."""
CLEAR_GAP = STEPS_PER_DOUBLING
"""Working has to draw at least twice what idling does."""
HIGHEST_STANDBY = 20
"""Watts. Something that can draw less than this at rest isn't resting when it draws more."""
AT_REST = 0.1
"""Something never that low rests at what it draws in the quietest tenth of the time."""
STRAY = 0.05
"""How much to leave out where idle and working meet: warming up, winding down. A share of whichever
took less time, or ten days of doing nothing would make an hour's work look like next to nothing."""
WORTH_AVOIDING = 0.01
"""A level in the gap that lasts this share of the working time is kept clear of."""

LONGEST_PAUSE = 600
"""Seconds. Longer than this is more likely the end than a pause."""
LONGEST_SPIKE = 60
LONGER_PAUSE = 2.5
LONGER_THAN_A_SPIKE = 4
"""How many times as long the next length up has to be. Stricter for spikes: taking a short run for
one hides it, while taking an end for a pause only makes Running turn off a bit later."""
USUAL = 1 / 3
"""Share of the breaks that have to be pauses. Boiling a kettle twice in a row now and then is two uses."""
MARGIN = 1.5
"""On top of the longest pause or spike seen: the next one may last longer."""
ROUND_STOPPED_FOR = 30
ROUND_RUNNING_FOR = 5


@dataclass(frozen=True)
class Stretch:
    start: float
    end: float
    watts: float | None

    @property
    def seconds(self) -> float:
        return self.end - self.start


@dataclass(frozen=True)
class KnownStretch(Stretch):
    """One with a reading."""

    watts: float


@dataclass(frozen=True)
class Suggestion:
    running_above_watts: int
    running_for_seconds: int
    stopped_for_seconds: int
    idle_watts: float
    """What it typically draws below that number of watts."""
    working_watts: float
    runs: list[Period]
    """When Running would have been on."""


def add_up_readings(sensors: list[list[Reading]]) -> list[Reading]:
    """Each sensor's readings, in order of time, as one series of totals."""
    now: list[float | None] = [None] * len(sensors)
    totals: dict[float, float | None] = {}
    changes = sorted((time, which, watts) for which, readings in enumerate(sensors) for time, watts in readings_as_keys(readings))
    for time, which, watts in changes:
        now[which] = None if watts < 0 else watts
        totals[time] = add_up_watts(now)
    return list(totals.items())


def readings_as_keys(readings: list[Reading]) -> list[tuple[float, float]]:
    """Without None, which can't be sorted. Below zero (power flowing back) counts as nothing used."""
    return [(time, -1.0 if watts is None else max(0.0, watts)) for time, watts in readings]


def suggest_running(readings: list[Reading], end: float) -> Suggestion | str:
    """end: until when the last reading holds. A text says why there's no suggestion."""
    stretches = [Stretch(time, until, watts) for (time, watts), (until, _) in pairwise([*readings, (end, None)]) if until > time]
    known = [KnownStretch(each.start, each.end, each.watts) for each in stretches if each.watts is not None]
    if sum(each.seconds for each in known) < SHORTEST_HISTORY:
        return NOT_ENOUGH_HISTORY
    above = find_watts_between(stretches, known)
    if above is None:
        return NO_CLEAR_GAP
    working = work_periods(stretches, above)
    stopped_for = suggest_stopped_for(working, stretches)
    running_for = suggest_running_for(working, stopped_for, stretches)
    runs = runs_by_the_rule(RunningRule(above, running_for, stopped_for), readings, end)
    if not runs:
        return NO_CLEAR_GAP
    return Suggestion(
        running_above_watts=above,
        running_for_seconds=running_for,
        stopped_for_seconds=stopped_for,
        idle_watts=typical_watts([each for each in known if each.watts <= above]),
        working_watts=typical_watts([each for each in known if each.watts > above]),
        runs=runs,
    )


# ── Watts ─────────────────────────────────────────────────────────────────
def step_of(watts: float) -> int:
    return round(log2(watts + SMALL_WATTS) * STEPS_PER_DOUBLING)


def watts_at(step: float) -> float:
    return 2 ** (step / STEPS_PER_DOUBLING) - SMALL_WATTS


def step_reached(steps: list[int], seconds_at: dict[int, float], seconds: float) -> int:
    """Going through the steps in this order, the one where that much time has passed."""
    left = seconds
    for step in steps:
        left -= seconds_at[step]
        if left < 0:
            return step
    return steps[-1]


def find_watts_between(stretches: list[Stretch], known: list[KnownStretch]) -> int | None:
    """In the widest gap between resting and real work. None if there's no clear one."""
    seconds_at: dict[int, float] = defaultdict(float)
    for each in known:
        seconds_at[step_of(each.watts)] += each.seconds
    steps = sorted(seconds_at)
    resting = step_reached(steps, seconds_at, AT_REST * sum(seconds_at.values())) + CLEAR_GAP // 2
    highest_idle = max(resting, step_of(HIGHEST_STANDBY))
    gaps = []
    for index in range(1, len(steps)):
        idle, work = steps[:index], steps[index:]
        stray = STRAY * min(sum(seconds_at[step] for step in side) for side in (idle, work))
        idle_top = step_reached(idle[::-1], seconds_at, stray)
        work_bottom = step_reached(work, seconds_at, stray)
        if idle_top <= highest_idle:
            gaps.append((work_bottom - idle_top, idle_top, work_bottom))
    for gap, idle_top, work_bottom in sorted(set(gaps), reverse=True):
        if gap < CLEAR_GAP:
            break
        above = middle_of_gap(idle_top, work_bottom, seconds_at)
        if is_real_work(work_periods(stretches, above), known, above):
            return above
    return None


def middle_of_gap(idle_top: int, work_bottom: int, seconds_at: dict[int, float]) -> int:
    """Clear of levels in between that do last a while, such as standby in something mostly switched off."""
    seconds_of_work = sum(seconds for step, seconds in seconds_at.items() if step >= work_bottom)
    levels = [step for step in sorted(seconds_at) if idle_top < step < work_bottom and seconds_at[step] >= WORTH_AVOIDING * seconds_of_work]
    low, high = max(pairwise([idle_top, *levels, work_bottom]), key=lambda pair: pair[1] - pair[0])
    return round_watts(watts_at(low), watts_at(high))


def round_watts(low: float, high: float) -> int:
    """A round number about halfway, by ratio. Always between the two."""
    middle = sqrt((low + SMALL_WATTS) * (high + SMALL_WATTS)) - SMALL_WATTS
    for unit in (100, 10, 5):
        rounded = round(middle / unit) * unit
        if middle >= 2 * unit and low < rounded < high:
            return min(rounded, HIGHEST_RUNNING_ABOVE_WATTS)
    return min(max(1, round(middle)), HIGHEST_RUNNING_ABOVE_WATTS)


def is_real_work(working: list[Period], known: list[KnownStretch], above: int) -> bool:
    lengths = [end - start for start, end in working]
    idling = sum(each.seconds for each in known if each.watts <= above)
    return bool(lengths) and max(lengths) >= SHORTEST_STRETCH_OF_WORK and sum(lengths) >= SHORTEST_WORK and idling >= SHORTEST_WORK


def typical_watts(stretches: list[KnownStretch]) -> float:
    """Half of the time it draws less, half of the time more."""
    left = sum(each.seconds for each in stretches) / 2
    for each in sorted(stretches, key=lambda each: each.watts):
        left -= each.seconds
        if left <= 0:
            return each.watts
    return 0.0


# ── Seconds ───────────────────────────────────────────────────────────────
def work_periods(stretches: list[Stretch], above: float) -> list[Period]:
    """Each time the power was above that number of watts without a break."""
    periods: list[Period] = []
    for each in stretches:
        if each.watts is None or each.watts <= above:
            continue
        if periods and periods[-1][1] == each.start:
            periods[-1] = (periods[-1][0], each.end)
        else:
            periods.append((each.start, each.end))
    return periods


def pauses_between(working: list[Period], stretches: list[Stretch]) -> list[Period]:
    """Without those in which a reading was lost: nobody knows what happened then."""
    lost = [each.start for each in stretches if each.watts is None]
    pauses = []
    for (_, start), (end, _) in pairwise(working):
        while lost and lost[0] < start:
            lost.pop(0)
        if not lost or lost[0] >= end:
            pauses.append((start, end))
    return pauses


def longest_short_one(lengths: list[float], longest: float, times_as_long: float, least_share: float = 0) -> float:
    """The longest one up to that length after which the next is clearly longer. 0 if there's none, or
    if fewer than that share of them are short."""
    in_order = sorted(lengths)
    return max(
        (
            shorter
            for count, (shorter, longer) in enumerate(pairwise(in_order), start=1)
            if shorter <= longest and longer >= times_as_long * shorter and count >= least_share * len(in_order)
        ),
        default=0,
    )


def with_margin(seconds: float, unit: int) -> int:
    return ceil(seconds * MARGIN / unit) * unit


def suggest_stopped_for(working: list[Period], stretches: list[Stretch]) -> int:
    pauses = [end - start for start, end in pauses_between(working, stretches)]
    # Before the first and after the last there's no knowing how long it was idle, only that it was long.
    around = [working[0][0] - stretches[0].start, stretches[-1].end - working[-1][1]]
    lengths = [*pauses, *(each for each in around if each > LONGEST_PAUSE)]
    return with_margin(longest_short_one(lengths, LONGEST_PAUSE, LONGER_PAUSE, USUAL), ROUND_STOPPED_FOR)


def suggest_running_for(working: list[Period], stopped_for: int, stretches: list[Stretch]) -> int:
    """Only spikes on their own count, not the short bursts a washing machine works in."""
    pauses = {end for start, end in pauses_between(working, stretches) if end - start < stopped_for}
    joined: list[Period] = []
    for start, end in working:
        joined.append((joined.pop()[0], end) if start in pauses else (start, end))
    spike = longest_short_one([end - start for start, end in joined], LONGEST_SPIKE, LONGER_THAN_A_SPIKE)
    return max(DEFAULT_RUNNING_FOR_SECONDS, with_margin(spike, ROUND_RUNNING_FOR))


# ── For the graph ─────────────────────────────────────────────────────────
def highest_watts(readings: list[Reading], start: float, end: float, steps: int) -> list[float | None]:
    """The highest reading in each step, so short work still shows. None: no reading in it."""
    highest: list[float | None] = [None] * steps
    length = (end - start) / steps
    for (time, watts), (until, _) in pairwise([*readings, (end, None)]):
        if watts is None or until <= time:
            continue
        for step in range(max(0, int((time - start) / length)), min(steps, ceil((until - start) / length))):
            before = highest[step]
            highest[step] = watts if before is None else max(before, watts)
    return highest


# ── What it would have meant ──────────────────────────────────────────────
def runs_by_the_rule(rule: RunningRule, readings: list[Reading], end: float) -> list[Period]:
    """When Running would have been on, by the very rule that decides it (power_monitoring.py)."""
    runs: list[Period] = []
    started: float | None = None

    def note(now: float) -> None:
        nonlocal started
        if rule.is_running(now) and started is None:
            started = now
        elif not rule.is_running(now) and started is not None:
            runs.append((started, now))
            started = None

    for (time, watts), (until, _) in pairwise([*readings, (end, None)]):
        rule.new_reading(watts, time)
        note(time)
        wait = rule.seconds_until_change(time)
        if wait is not None and time + wait < until:
            note(time + wait)
    if started is not None:
        runs.append((started, end))
    return runs
