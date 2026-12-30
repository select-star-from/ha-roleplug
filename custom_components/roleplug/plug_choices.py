"""Which entities can be chosen as plugs for a virtual switch.

WHAT THIS DOES
    Plugs are the entities that switch on and off (switches, lights, fans, toggles),
    leaving out:
        RolePlug's own entities     a virtual switch can't sit behind another one.
        A plug's settings           its child lock or LED switch (Home Assistant marks
                                    these as configuration or diagnostic).
        Unassignable plugs          chosen on the Plugs tab. Still offered to a switch
                                    that already has them, so nothing is taken away.
    New plugs are assignable: only the unassignable ones are remembered.
READS
    The plugs' states and devices, the entity registry, and RolePlug's own storage file.
WRITES
    RolePlug's own storage file (.storage/roleplug.plug_choices). Kept apart from
    RolePlug's settings, because changing those restarts every virtual switch.
"""

from typing import Any

from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry
from homeassistant.helpers.storage import Store
from homeassistant.util.hass_dict import HassKey

from .group_members import is_group
from .other_virtual_switches import entities_made_by_virtual_switches
from .plug_details import describe_plug
from .settings_keys import DOMAIN, SWITCHABLE_PLUG_DOMAINS

STORE_KEY = f"{DOMAIN}.plug_choices"
STORE_VERSION = 1
NOT_ASSIGNABLE = "not_assignable"
SETTINGS_OF_A_PLUG = (EntityCategory.CONFIG, EntityCategory.DIAGNOSTIC)
FRIENDLY_NAME = "friendly_name"


class PlugChoices:
    """The unassignable plugs, loaded once when RolePlug loads and saved on every change."""

    def __init__(self, hass: HomeAssistant) -> None:
        self.store: Store[dict[str, list[str]]] = Store(hass, STORE_VERSION, STORE_KEY)
        self.not_assignable: set[str] = set()

    async def load(self) -> None:
        saved = await self.store.async_load() or {}
        self.not_assignable = set(saved.get(NOT_ASSIGNABLE, []))

    async def set_assignable(self, entity_id: str, assignable: bool) -> None:
        if assignable:
            self.not_assignable.discard(entity_id)
        else:
            self.not_assignable.add(entity_id)
        await self.store.async_save({NOT_ASSIGNABLE: sorted(self.not_assignable)})

    async def forget(self) -> None:
        """RolePlug was removed: delete its file."""
        self.not_assignable = set()
        await self.store.async_remove()


PLUG_CHOICES: HassKey[PlugChoices] = HassKey(f"{DOMAIN}_plug_choices")


async def load_plug_choices(hass: HomeAssistant) -> None:
    hass.data[PLUG_CHOICES] = PlugChoices(hass)
    await hass.data[PLUG_CHOICES].load()


def plug_choices(hass: HomeAssistant) -> PlugChoices:
    return hass.data[PLUG_CHOICES]


def unassignable_plugs(hass: HomeAssistant) -> set[str]:
    return plug_choices(hass).not_assignable


def is_a_plugs_setting(hass: HomeAssistant, entity_id: str) -> bool:
    registered = entity_registry.async_get(hass).async_get(entity_id)
    return bool(registered and registered.entity_category in SETTINGS_OF_A_PLUG)


def every_plug(hass: HomeAssistant) -> list[str]:
    """Every entity that could be a plug, assignable or not."""
    made_by_roleplug = set(entities_made_by_virtual_switches(hass))
    return [
        state.entity_id
        for state in hass.states.async_all(SWITCHABLE_PLUG_DOMAINS)
        if state.entity_id not in made_by_roleplug and not is_a_plugs_setting(hass, state.entity_id)
    ]


def name_of_plug(hass: HomeAssistant, entity_id: str) -> str:
    """Its name as Home Assistant shows it; the entity id if it no longer exists."""
    state = hass.states.get(entity_id)
    return state.attributes.get(FRIENDLY_NAME, entity_id) if state else entity_id


def plugs_on_offer(hass: HomeAssistant, keep: list[str]) -> list[dict[str, Any]]:
    """The plugs to choose from, sorted by name, and what kind of plug each is. keep: the plugs the switch being changed already has."""
    hidden = unassignable_plugs(hass) - set(keep)
    offered = [
        {"entity_id": plug, "name": name_of_plug(hass, plug), "is_group": is_group(hass, plug), **describe_plug(hass, plug)}
        for plug in every_plug(hass)
        if plug not in hidden
    ]
    return sorted(offered, key=lambda plug: plug["name"].casefold())


def hidden_from_plug_picker(hass: HomeAssistant, keep: list[str]) -> list[str]:
    """For the forms' plug picker, which offers every switch, light, fan and toggle unless told otherwise."""
    made_by_roleplug = entities_made_by_virtual_switches(hass)
    settings_of_plugs = [
        registered.entity_id
        for registered in entity_registry.async_get(hass).entities.values()
        if registered.entity_category in SETTINGS_OF_A_PLUG
    ]
    return sorted((set(made_by_roleplug) | set(settings_of_plugs) | unassignable_plugs(hass)) - set(keep))
