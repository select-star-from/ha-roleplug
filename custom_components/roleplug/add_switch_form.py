"""The "Create virtual switch" form: Basics -> Plugs -> Extras.

WHAT THIS DOES
    Opened by "Create virtual switch" on RolePlug's page. Three short steps, each
    checked (save_switch.py) before moving on. The last step saves the new
    switch as a sub-entry of the RolePlug entry; __init__.py then starts it.
    "Show as" is chosen here only: Edit setup never offers it, so it stays fixed.
"""

from typing import Any

from homeassistant.config_entries import ConfigSubentryFlow, SubentryFlowResult
from homeassistant.util import slugify

from .device_contents import AUTOMATIC_SCHEDULE, ENTITY_PLATFORM_OF
from .form_sections import basics_section, extras_section, plugs_section
from .plug_choices import hidden_from_plug_picker
from .plug_power_sensors import suggested_power_sensors
from .save_switch import (
    ADDING_A_NEW_SWITCH,
    NO_PROBLEMS,
    problems_with,
    settings_with,
)
from .settings_keys import (
    AREA,
    DEFAULT_SETTINGS,
    ICON,
    NAME,
    PLUGS,
    SHOW_AS,
    SHOW_AS_SWITCH,
)
from .shared_texts import shared_texts

SCHEDULE_PLATFORM = ENTITY_PLATFORM_OF[AUTOMATIC_SCHEDULE]

RUNNING_HELP = "step.power.description"
SCHEDULE_HELP = "step.schedule_switch.description"
IN_SERVICE_HELP = "step.shared_plugs.data_description.in_service"
"""The explanations the Extras step shows together."""

class AddSwitchSteps(ConfigSubentryFlow):
    """The Add steps of the virtual switch form (config_flow.py puts it together)."""

    def __init__(self) -> None:
        super().__init__()
        self.answers: dict[str, Any] = {SHOW_AS: SHOW_AS_SWITCH, **DEFAULT_SETTINGS}
        """What has been filled in so far, starting from the defaults."""

    # Step 1 of 3
    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> SubentryFlowResult:
        """Basics: name, switch or light, area."""
        problems = NO_PROBLEMS
        if user_input is not None:
            user_input[NAME] = user_input[NAME].strip()
            problems = problems_with(self.hass, user_input, ADDING_A_NEW_SWITCH)
            for can_be_cleared in (AREA, ICON):  # a cleared field isn't sent at all
                self.answers.pop(can_be_cleared, None)
            self.answers.update(user_input)
            if not problems:
                return await self.async_step_add_plugs()
        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(
                basics_section(can_choose_show_as=True), self.answers
            ),
            errors=problems.by_field,
        )

    # Step 2 of 3
    async def async_step_add_plugs(self, user_input: dict[str, Any] | None = None) -> SubentryFlowResult:
        """Plugs: which real switches, and when it shows as on. None yet is fine."""
        if user_input is not None:
            self.answers.update({PLUGS: [], **user_input})
            return await self.async_step_add_extras()
        return self.async_show_form(
            step_id="add_plugs",
            data_schema=self.add_suggested_values_to_schema(
                plugs_section(hidden_from_plug_picker(self.hass, keep=[])), self.answers
            ),
        )

    # Step 3 of 3
    async def async_step_add_extras(self, user_input: dict[str, Any] | None = None) -> SubentryFlowResult:
        """Extras (optional): power monitoring and the schedule switch. Then create."""
        problems = NO_PROBLEMS
        if user_input is not None:
            problems = problems_with(self.hass, user_input, ADDING_A_NEW_SWITCH)
            self.answers.update(user_input)
            if not problems:
                return self.create_the_switch()
        name = self.answers[NAME]
        # What Home Assistant will name it, from the switch's name (no switch exists yet to look up).
        schedule_entity = f"{SCHEDULE_PLATFORM}.{slugify(name)}_{AUTOMATIC_SCHEDULE}"
        texts = await shared_texts(self.hass, self.hass.config.language)
        return self.async_show_form(
            step_id="add_extras",
            data_schema=self.add_suggested_values_to_schema(
                extras_section(), {**suggested_power_sensors(self.hass, self.answers[PLUGS]), **self.answers}
            ),
            errors=problems.by_field,
            description_placeholders={
                # The form only takes plugs, so no switch in it can have counted their energy already.
                "running": texts[RUNNING_HELP].replace("{already_counted}", ""),
                "schedule": texts[SCHEDULE_HELP].replace("{name}", name).replace("{schedule_entity}", schedule_entity),
                "in_service": texts[IN_SERVICE_HELP],
            },
        )

    def create_the_switch(self) -> SubentryFlowResult:
        settings = settings_with(self.hass, self.answers, ADDING_A_NEW_SWITCH)
        return self.async_create_entry(title=settings[NAME], data=settings)
