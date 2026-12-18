"""The "Add a virtual switch" form: Basics -> Plugs -> Extras.

WHAT THIS DOES
    Three short steps, each checked by setup_checks.py before moving on.
    The last step saves one config entry: "Show as" in its data (fixed forever),
    everything else in its options (changeable later with Edit setup).
"""

from typing import Any

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.core import callback

from .edit_setup_form import EditSetupForm
from .form_sections import basics_section, clash_placeholders, extras_section, plugs_section
from .other_virtual_switches import (
    entities_made_by_virtual_switches,
    names_of_other_switches,
    plugs_used_by_other_switches,
)
from .settings_keys import (
    DEFAULT_SETTINGS,
    DOMAIN,
    NAME,
    PLUGS,
    POWER_MONITORING,
    POWER_SENSOR,
    SHOW_AS,
    SHOW_AS_SWITCH,
)
from .setup_checks import check_basics, check_plugs, check_power_monitoring

ADDING_A_NEW_SWITCH = None
"""While adding there is no "this switch" yet, so every saved switch counts as "other"."""

class AddSwitchForm(ConfigFlow, domain=DOMAIN):
    """Home Assistant calls this a config flow. One run = one new virtual switch."""

    VERSION = 1

    def __init__(self) -> None:
        self.answers: dict[str, Any] = {SHOW_AS: SHOW_AS_SWITCH, **DEFAULT_SETTINGS}

    @staticmethod
    @callback
    def async_get_options_flow(config_entry) -> OptionsFlow:
        """The "Configure" button on an existing switch opens Edit setup."""
        return EditSetupForm()

    # Step 1 of 3
    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Basics: name, switch or light, area."""
        problems: dict[str, str] = {}
        if user_input is not None:
            user_input[NAME] = user_input[NAME].strip()
            problems = check_basics(
                user_input[NAME], names_of_other_switches(self.hass, ADDING_A_NEW_SWITCH)
            )
            self.answers.update(user_input)
            if not problems:
                return await self.async_step_plugs()
        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(
                basics_section(can_choose_show_as=True), self.answers
            ),
            errors=problems,
        )

    # Step 2 of 3
    async def async_step_plugs(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Plugs: which real switches, and when it shows as on."""
        problems: dict[str, str] = {}
        plugs_used_elsewhere = plugs_used_by_other_switches(self.hass, ADDING_A_NEW_SWITCH)
        if user_input is not None:
            problems = check_plugs(user_input[PLUGS], plugs_used_elsewhere)
            self.answers.update(user_input)
            if not problems:
                return await self.async_step_extras()
        return self.async_show_form(
            step_id="plugs",
            data_schema=self.add_suggested_values_to_schema(
                plugs_section(entities_made_by_virtual_switches(self.hass)), self.answers
            ),
            errors=problems,
            description_placeholders=clash_placeholders(
                self.answers.get(PLUGS, []), plugs_used_elsewhere
            ),
        )

    # Step 3 of 3
    async def async_step_extras(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Extras (optional): power monitoring and the schedule switch. Then create."""
        problems: dict[str, str] = {}
        if user_input is not None:
            problems = check_power_monitoring(
                user_input[POWER_MONITORING], user_input.get(POWER_SENSOR)
            )
            self.answers.update(user_input)
            if not problems:
                return self.create_the_switch()
        return self.async_show_form(
            step_id="extras",
            data_schema=self.add_suggested_values_to_schema(extras_section(), self.answers),
            errors=problems,
        )

    def create_the_switch(self) -> ConfigFlowResult:
        fixed_forever = {SHOW_AS: self.answers.pop(SHOW_AS)}
        return self.async_create_entry(
            title=self.answers[NAME], data=fixed_forever, options=self.answers
        )
