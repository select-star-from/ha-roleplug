"""In service by date: making the changes, on the day and after a restart.

WHAT THIS DOES
    For each virtual switch with dates, when RolePlug starts and every midnight
    after that: if a change is due (season_dates.py), put the switch in service
    (taking switches that share its plugs out, as Put in service does) or out of
    service. The day of the last change made is remembered, so each change happens
    once: a restart doesn't undo In service being changed by hand, and a date
    missed while Home Assistant was off is caught up when it starts.
    Changing the dates forgets the last change, so the new dates act at once.
    A switch may have a first day, a last day, or both.
    Each switch is told about the new day first, for Energy this season (season_energy.py).
READS
    Each switch's two dates, today's local date, RolePlug's own storage file.
WRITES
    In service, on the switch and the ones it takes over from.
    RolePlug's own storage file (.storage/roleplug.season_changes).
"""

from collections.abc import Callable, Iterable
from datetime import date, datetime

from homeassistant.core import HomeAssistant
from homeassistant.helpers.event import async_track_time_change
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util
from homeassistant.util.hass_dict import HassKey

from .season_dates import change_due
from .settings_keys import DOMAIN, IN_SERVICE_FROM, IN_SERVICE_UNTIL
from .virtual_switch import VirtualSwitch

STORE_KEY = f"{DOMAIN}.season_changes"
STORE_VERSION = 1
DATES = "dates"
MADE_ON = "made_on"
MIDNIGHT = {"hour": 0, "minute": 0, "second": 0}


class ChangesMade:
    """For each switch: {dates: "12-01/01-06", made_on: "2026-12-01"}. Loaded once, saved on every change."""

    def __init__(self, hass: HomeAssistant) -> None:
        self.store: Store[dict[str, dict[str, str]]] = Store(hass, STORE_VERSION, STORE_KEY)
        self.made: dict[str, dict[str, str]] = {}

    async def load(self) -> None:
        self.made = await self.store.async_load() or {}

    def made_on(self, switch_id: str, dates: str) -> date | None:
        """None if nothing was made yet for these dates (or the dates have changed since)."""
        record = self.made.get(switch_id)
        if not record or record[DATES] != dates:
            return None
        return date.fromisoformat(record[MADE_ON])

    async def remember(self, switch_id: str, dates: str, day: date) -> None:
        self.made[switch_id] = {DATES: dates, MADE_ON: day.isoformat()}
        await self.store.async_save(self.made)

    async def forget(self) -> None:
        """RolePlug was removed: delete its file."""
        self.made = {}
        await self.store.async_remove()


CHANGES_MADE: HassKey[ChangesMade] = HassKey(f"{DOMAIN}_season_changes")


async def load_changes_made(hass: HomeAssistant) -> None:
    hass.data[CHANGES_MADE] = ChangesMade(hass)
    await hass.data[CHANGES_MADE].load()


def changes_made(hass: HomeAssistant) -> ChangesMade:
    return hass.data[CHANGES_MADE]


DATES_SEPARATOR = "/"


def dates_of(virtual_switch: VirtualSwitch) -> tuple[str | None, str | None]:
    """(first day, last day): either may be None."""
    return virtual_switch.settings.get(IN_SERVICE_FROM), virtual_switch.settings.get(IN_SERVICE_UNTIL)


def dates_key(starts: str | None, ends: str | None) -> str:
    """How the dates are remembered with the last change: "12-01/01-06", "12-01/", "/01-06"."""
    return f"{starts or ''}{DATES_SEPARATOR}{ends or ''}"


async def make_due_changes(hass: HomeAssistant, virtual_switches: Iterable[VirtualSwitch]) -> None:
    """Those whose day has come, in the order of their days, so catching up after a while ends the same way as being on all along.
    On the same day, going out comes first: a switch handing a plug over lets go before the next goes in."""
    today = dt_util.now().date()
    due = []
    for virtual_switch in virtual_switches:
        starts, ends = dates_of(virtual_switch)
        if not starts and not ends:
            continue
        dates = dates_key(starts, ends)
        change = change_due(today, starts, ends, changes_made(hass).made_on(virtual_switch.switch_id, dates))
        if change:
            due.append((virtual_switch, dates, change))
        elif changes_made(hass).made_on(virtual_switch.switch_id, dates) is None:
            # Just set, and nothing to do yet: start counting from today.
            await changes_made(hass).remember(virtual_switch.switch_id, dates, today)
    for virtual_switch, dates, change in sorted(due, key=lambda each: (each[2].day, each[2].in_service)):
        if change.in_service:
            virtual_switch.put_in_service()
        else:
            virtual_switch.set_in_service(False)
        await changes_made(hass).remember(virtual_switch.switch_id, dates, change.day)


async def start_the_day(hass: HomeAssistant, virtual_switches: list[VirtualSwitch]) -> None:
    for virtual_switch in virtual_switches:
        virtual_switch.new_day(dt_util.now().date())
    await make_due_changes(hass, virtual_switches)


async def follow_season_dates(hass: HomeAssistant, virtual_switches: list[VirtualSwitch]) -> Callable[[], None]:
    """Make any change due now, then check again every midnight. Returns a stop function."""
    await start_the_day(hass, virtual_switches)

    async def at_midnight(_now: datetime) -> None:
        await start_the_day(hass, virtual_switches)

    return async_track_time_change(hass, at_midnight, **MIDNIGHT)
