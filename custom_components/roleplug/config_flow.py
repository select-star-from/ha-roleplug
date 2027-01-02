"""Installing RolePlug, and the "Create virtual switch" button on its page.

WHAT THIS DOES
    Install: Devices & services > Add integration > RolePlug saves the one RolePlug
    entry and says it's ready. It adds no virtual switch and asks no questions.
    RolePlug can only be installed once (manifest.json: single_config_entry).
    Each virtual switch is then a sub-entry of that one entry:
        Create virtual switch (on RolePlug's page) -> add_switch_form.py
        Reconfigure (on a virtual switch)       -> edit_setup_form.py
    Both are steps of the same form, VirtualSwitchForm, as Home Assistant expects.
"""

from typing import Any

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    ConfigSubentryFlow,
)
from homeassistant.core import callback

from .add_switch_form import AddSwitchSteps
from .edit_setup_form import EditSetupSteps
from .settings_keys import DOMAIN, INTEGRATION_TITLE, VIRTUAL_SWITCH

ENTRY_VERSION = 2
ENTRY_MINOR_VERSION = 3
"""Minor version 2: power monitoring split into Running and Energy use.
Minor version 3: several power sensors instead of one. Both upgrades are in settings_upgrades.py."""
"""Version 1 saved one entry per switch. Version 2 is one RolePlug entry holding every switch."""

NOTHING_TO_SAVE: dict[str, Any] = {}
"""The RolePlug entry itself has no settings; the switches inside it do."""


class InstallRolePlug(ConfigFlow, domain=DOMAIN):
    """Home Assistant calls this a config flow. It runs once, when RolePlug is installed."""

    VERSION = ENTRY_VERSION
    MINOR_VERSION = ENTRY_MINOR_VERSION

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Save the RolePlug entry. Home Assistant then shows the "ready" message from strings.json."""
        return self.async_create_entry(title=INTEGRATION_TITLE, data=NOTHING_TO_SAVE)

    @classmethod
    @callback
    def async_get_supported_subentry_types(
        cls, config_entry: ConfigEntry
    ) -> dict[str, type[ConfigSubentryFlow]]:
        """Puts a "Create virtual switch" button on RolePlug's page, and Reconfigure on each switch."""
        return {VIRTUAL_SWITCH: VirtualSwitchForm}


class VirtualSwitchForm(AddSwitchSteps, EditSetupSteps, ConfigSubentryFlow):
    """Home Assistant calls this a sub-entry flow. One run adds a virtual switch (starting at
    async_step_user) or edits one (starting at async_step_reconfigure)."""
