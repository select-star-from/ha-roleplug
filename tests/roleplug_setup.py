"""Test helpers: install RolePlug, then add, change and edit virtual switches in it.

RolePlug is installed once (one config entry). Each virtual switch is a sub-entry
of it, added with "Create virtual switch" and edited with Reconfigure. These helpers
do the same things the Home Assistant UI does, so the tests read like a user's steps.
"""

from string import Formatter
from types import MappingProxyType
from typing import Any

from homeassistant import config_entries
from homeassistant.config_entries import ConfigEntry, ConfigSubentry
from homeassistant.core import HomeAssistant
from pytest_homeassistant.common import MockConfigEntry

from custom_components.roleplug.config_flow import ENTRY_MINOR_VERSION, ENTRY_VERSION
from custom_components.roleplug.settings_keys import (
    DEFAULT_SETTINGS,
    DOMAIN,
    INTEGRATION_TITLE,
    NAME,
    PLUGS,
    SHOW_AS,
    SHOW_AS_SWITCH,
    VIRTUAL_SWITCH,
)
from custom_components.roleplug.shared_texts import shared_texts

MENU_CHOICE = "next_step_id"
"""What Home Assistant sends when a menu item is picked."""


def roleplug_entry(hass: HomeAssistant) -> ConfigEntry | None:
    entries = hass.config_entries.async_entries(DOMAIN)
    return entries[0] if entries else None


async def install_roleplug(hass: HomeAssistant) -> ConfigEntry:
    """Install RolePlug once, as if added from Devices & services. Later calls reuse it."""
    entry = roleplug_entry(hass)
    if entry is not None:
        return entry
    entry = MockConfigEntry(domain=DOMAIN, title=INTEGRATION_TITLE, version=ENTRY_VERSION,
        minor_version=ENTRY_MINOR_VERSION, data={})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def create_switch(hass: HomeAssistant, name: str, plugs: list[str], **settings: Any) -> str:
    """Save a virtual switch directly (as the Add form would). Returns its id."""
    entry = await install_roleplug(hass)
    subentry = ConfigSubentry(
        data=MappingProxyType(
            {SHOW_AS: SHOW_AS_SWITCH, **DEFAULT_SETTINGS, NAME: name, PLUGS: plugs, **settings}
        ),
        subentry_type=VIRTUAL_SWITCH,
        title=name,
        unique_id=None,
    )
    hass.config_entries.async_add_subentry(entry, subentry)
    await hass.async_block_till_done()
    return subentry.subentry_id


def settings_of(hass: HomeAssistant, switch_id: str) -> dict[str, Any]:
    return dict(roleplug_entry(hass).subentries[switch_id].data)


def title_of(hass: HomeAssistant, switch_id: str) -> str:
    return roleplug_entry(hass).subentries[switch_id].title


async def change_switch(hass: HomeAssistant, switch_id: str, **changes: Any) -> None:
    """Save new settings directly (as Edit setup would)."""
    entry = roleplug_entry(hass)
    subentry = entry.subentries[switch_id]
    hass.config_entries.async_update_subentry(entry, subentry, data={**subentry.data, **changes})
    await hass.async_block_till_done()


async def remove_switch(hass: HomeAssistant, switch_id: str) -> None:
    hass.config_entries.async_remove_subentry(roleplug_entry(hass), switch_id)
    await hass.async_block_till_done()


def running_switch(hass: HomeAssistant, switch_id: str):
    """The running VirtualSwitch, to poke it directly."""
    return roleplug_entry(hass).runtime_data[switch_id]


# ── Driving the forms ─────────────────────────────────────────────────────
async def nothing_unfilled(hass: HomeAssistant, result):
    """Fails if the form on screen has a {name} left in its texts, or in what they're filled in with."""
    if "step_id" not in result:
        return result  # saved, or closed
    filled_in = result["description_placeholders"] or {}
    on_screen = (f"step.{result['step_id']}.", *(f"error.{error}" for error in (result.get("errors") or {}).values()))
    texts = await shared_texts(hass, "en")
    left = {name: text for name, text in filled_in.items() if "{" in text}
    left |= {key: text for key, text in texts.items()
        if key.startswith(on_screen) and not {name for _, name, _, _ in Formatter().parse(text) if name} <= filled_in.keys()}
    assert not left, f"Shown with a {{name}} still in it: {left}"
    return result


async def start_adding(hass: HomeAssistant):
    """Press "Create virtual switch" on RolePlug's page."""
    entry = await install_roleplug(hass)
    return await nothing_unfilled(hass, await hass.config_entries.subentries.async_init(
        (entry.entry_id, VIRTUAL_SWITCH), context={"source": config_entries.SOURCE_USER}
    ))


async def open_edit_setup(hass: HomeAssistant, switch_id: str):
    """Press Reconfigure on a virtual switch: opens the Edit setup menu."""
    return await nothing_unfilled(hass, await hass.config_entries.subentries.async_init(
        (roleplug_entry(hass).entry_id, VIRTUAL_SWITCH),
        context={"source": config_entries.SOURCE_RECONFIGURE, "subentry_id": switch_id},
    ))


async def answer(hass: HomeAssistant, result, user_input: dict[str, Any]):
    """Fill in the form on screen and press Submit (or pick a menu item)."""
    return await nothing_unfilled(hass, await hass.config_entries.subentries.async_configure(result["flow_id"], user_input))


async def open_section(hass: HomeAssistant, switch_id: str, section: str):
    result = await open_edit_setup(hass, switch_id)
    return await answer(hass, result, {MENU_CHOICE: section})
