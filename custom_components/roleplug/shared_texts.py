"""The explanations in strings.json, read back in the user's language.

WHAT THIS DOES
    Home Assistant doesn't allow one text in strings.json to be stitched together
    from others. Where a form shows several explanations at once, its text holds
    {placeholders} and they are filled from here. The page reads the same texts.
READS
    translations/<language>.json, through Home Assistant.
WRITES
    Nothing.
"""

from homeassistant.core import HomeAssistant
from homeassistant.helpers.translation import async_get_translations

from .settings_keys import DOMAIN, VIRTUAL_SWITCH

TEXTS_CATEGORY = "config_subentries"
TEXTS_PREFIX = f"component.{DOMAIN}.{TEXTS_CATEGORY}.{VIRTUAL_SWITCH}."
"""Translations come keyed like component.roleplug.config_subentries.virtual_switch.step.power.description."""


async def shared_texts(hass: HomeAssistant, language: str) -> dict[str, str]:
    """Every text of the virtual switch form, keyed like "step.power.description"."""
    found = await async_get_translations(hass, language, TEXTS_CATEGORY, [DOMAIN])
    return {key.removeprefix(TEXTS_PREFIX): text for key, text in found.items() if key.startswith(TEXTS_PREFIX)}
