"""The automations and scripts RolePlug changed, with how they were, so it can be undone.

WHAT THIS DOES
    Two kinds of change: using a virtual switch instead of a plug, and checking its Automatic schedule.
    Home Assistant's own editor saves the change (the page asks it to: move-automation.js). This
    only keeps the versions: the first is how it was before RolePlug, the last is what RolePlug made
    of it. Changed again, for another plug? It still goes back to the first, unless someone edited it
    in between: then that edited version is the one to go back to.
READS
    .storage/roleplug.moved_automations
WRITES
    The same file, on every change.
"""

from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store
from homeassistant.util.hass_dict import HassKey

from .settings_keys import DOMAIN

STORE_KEY = f"{DOMAIN}.moved_automations"
STORE_VERSION = 1

KIND, CONFIG_ID, NAME, SWITCHES, VERSIONS = "kind", "config_id", "name", "switches", "versions"
ADDED_CHECK = "added_check"
"""For each of SWITCHES: whether it now checks its schedule, instead of now using it."""
ONLY_THE_ORIGINAL = 1

type Settings = dict[str, Any]


class MovedAutomations:
    def __init__(self, hass: HomeAssistant) -> None:
        self.store: Store[dict[str, dict[str, Any]]] = Store(hass, STORE_VERSION, STORE_KEY)
        self.moved: dict[str, dict[str, Any]] = {}

    async def load(self) -> None:
        self.moved = await self.store.async_load() or {}

    def everything(self) -> list[dict[str, Any]]:
        """For the page, sorted by name."""
        return sorted(
            (
                {
                    **{key: record[key] for key in (KIND, CONFIG_ID, NAME)},
                    SWITCHES: switches_in(record, added_check=False),
                    "schedules": switches_in(record, added_check=True),
                    "before": record[VERSIONS][0],
                    "after": record[VERSIONS][-1],
                }
                for record in self.moved.values()
            ),
            key=lambda each: each[NAME].casefold(),
        )

    async def remember(
        self, kind: str, config_id: str, name: str, switch: str, before: Settings, after: Settings, added_check: bool = False
    ) -> None:
        """Just before it's saved."""
        record = self.moved.get(key_of(kind, config_id))
        if record is None or record[VERSIONS][-1] != before:
            record = {KIND: kind, CONFIG_ID: config_id, SWITCHES: [], ADDED_CHECK: [], VERSIONS: [before]}
        self.moved[key_of(kind, config_id)] = {
            **record,
            NAME: name,
            SWITCHES: [*record[SWITCHES], switch],
            ADDED_CHECK: [*checks_in(record), added_check],
            VERSIONS: [*record[VERSIONS], after],
        }
        await self.store.async_save(self.moved)

    async def was_not_saved(self, kind: str, config_id: str) -> None:
        """Home Assistant refused the last version."""
        record = self.moved.get(key_of(kind, config_id))
        if record is None:
            return
        record = {**record, SWITCHES: record[SWITCHES][:-1], ADDED_CHECK: checks_in(record)[:-1], VERSIONS: record[VERSIONS][:-1]}
        if len(record[VERSIONS]) == ONLY_THE_ORIGINAL:
            await self.forget(kind, config_id)
            return
        self.moved[key_of(kind, config_id)] = record
        await self.store.async_save(self.moved)

    async def forget(self, kind: str, config_id: str) -> None:
        """Undone, or kept for good."""
        self.moved.pop(key_of(kind, config_id), None)
        await self.store.async_save(self.moved)

    async def forget_everything(self) -> None:
        """RolePlug was removed: delete its file."""
        self.moved = {}
        await self.store.async_remove()


def checks_in(record: dict[str, Any]) -> list[bool]:
    """A record from before RolePlug could add the check doesn't have them."""
    return record.get(ADDED_CHECK) or [False] * len(record[SWITCHES])


def switches_in(record: dict[str, Any], added_check: bool) -> list[str]:
    """Each once."""
    each = zip(record[SWITCHES], checks_in(record), strict=True)
    return list(dict.fromkeys(switch for switch, is_check in each if is_check == added_check))


def key_of(kind: str, config_id: str) -> str:
    return f"{kind}/{config_id}"


MOVED_AUTOMATIONS: HassKey[MovedAutomations] = HassKey(f"{DOMAIN}_moved_automations")


async def load_moved_automations(hass: HomeAssistant) -> None:
    hass.data[MOVED_AUTOMATIONS] = MovedAutomations(hass)
    await hass.data[MOVED_AUTOMATIONS].load()


def moved_automations(hass: HomeAssistant) -> MovedAutomations:
    return hass.data[MOVED_AUTOMATIONS]
