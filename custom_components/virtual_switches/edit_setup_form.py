"""The "Edit setup" form: a menu of sections; change one, the others stay as they are.

WHAT THIS DOES
    Opens on a menu showing a one-line summary of each section. Picking one
    shows just that section, checked by setup_checks.py. Saving stores the new
    options; __init__.py then restarts the switch with them.
    "Show as" isn't offered: changing it would change the entity id.
"""

from typing import Any

from homeassistant.config_entries import ConfigFlowResult, OptionsFlow

from .device import current_area_of_device, move_device_to_area
from .form_sections import (
    basics_section,
    clash_placeholders,
    plugs_section,
    power_monitoring_section,
    schedule_switch_section,
)
from .other_virtual_switches import (
    entities_made_by_virtual_switches,
    names_of_other_switches,
    plugs_used_by_other_switches,
)
from .settings_keys import (
    AREA,
    DEFAULT_SETTINGS,
    NAME,
    PLUGS,
    POWER_MONITORING,
    POWER_SENSOR,
    RUNNING_ABOVE_WATTS,
    RUNNING_FOR_SECONDS,
    SCHEDULE_SWITCH,
    SHOWS_ON_WHEN,
    SHOWS_ON_WHEN_ALL_PLUGS_ARE_ON,
)
from .setup_checks import check_basics, check_plugs, check_power_monitoring

ONE_PLUG = 1
"""With a single plug, "any" and "all" mean the same thing, so the summary leaves it out."""

SECTIONS = ["basics", "plugs", "power_monitoring", "schedule_switch"]
"""Menu order. Each name is also a step below and a label in strings.json."""

# Words used in the menu's one-line summaries.
NOTHING = "none"
SUMMARY_SEPARATOR = ", "
ON_WHEN_ALL_ARE_ON = " (on when all are on)"
ON_WHEN_ANY_IS_ON = " (on when any is on)"
NO_SENSOR_YET = "no sensor yet"
POWER_MONITORING_OFF = "off"
SCHEDULE_SWITCH_ADDED = "added"
POWER_SUMMARY = "{sensor}, running above {watts:g} W for {seconds:g} s"


class EditSetupForm(OptionsFlow):
    """Home Assistant calls this an options flow. Opened by "Configure" on a virtual switch."""

    @property
    def current(self) -> dict[str, Any]:
        """The settings as saved now, with defaults for anything missing."""
        return {**DEFAULT_SETTINGS, **self.config_entry.options}

    # ── The menu ──────────────────────────────────────────────────────────
    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Show the menu, with the current value of each section as its summary."""
        return self.async_show_menu(
            step_id="init", menu_options=SECTIONS, description_placeholders=self.summaries()
        )

    def summaries(self) -> dict[str, str]:
        settings = self.current
        plugs = settings.get(PLUGS, [])
        shows_on = (
            ON_WHEN_ALL_ARE_ON
            if settings[SHOWS_ON_WHEN] == SHOWS_ON_WHEN_ALL_PLUGS_ARE_ON
            else ON_WHEN_ANY_IS_ON
        )
        power = (
            POWER_SUMMARY.format(
                sensor=settings.get(POWER_SENSOR) or NO_SENSOR_YET,
                watts=settings[RUNNING_ABOVE_WATTS],
                seconds=settings[RUNNING_FOR_SECONDS],
            )
            if settings[POWER_MONITORING]
            else POWER_MONITORING_OFF
        )
        return {
            "name": settings.get(NAME, self.config_entry.title),
            "plugs": (SUMMARY_SEPARATOR.join(plugs) or NOTHING) + (shows_on if len(plugs) > ONE_PLUG else ""),
            "power_monitoring": power,
            "schedule_switch": SCHEDULE_SWITCH_ADDED if settings[SCHEDULE_SWITCH] else NOTHING,
        }

    # ── The sections ──────────────────────────────────────────────────────
    async def async_step_basics(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        problems: dict[str, str] = {}
        if user_input is not None:
            user_input[NAME] = user_input[NAME].strip()
            problems = check_basics(
                user_input[NAME], names_of_other_switches(self.hass, self.config_entry.entry_id)
            )
            if not problems:
                # The device page may have moved the device; only move it if the form's area changed.
                if user_input.get(AREA) != current_area_of_device(self.hass, self.config_entry.entry_id):
                    move_device_to_area(self.hass, self.config_entry.entry_id, user_input.get(AREA))
                self.hass.config_entries.async_update_entry(self.config_entry, title=user_input[NAME])
                return self.save(user_input)
        shown_values = {
            **self.current,
            AREA: current_area_of_device(self.hass, self.config_entry.entry_id),
            **(user_input or {}),
        }
        return self.async_show_form(
            step_id="basics",
            data_schema=self.add_suggested_values_to_schema(
                basics_section(can_choose_show_as=False), shown_values
            ),
            errors=problems,
        )

    async def async_step_plugs(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        problems: dict[str, str] = {}
        plugs_used_elsewhere = plugs_used_by_other_switches(self.hass, self.config_entry.entry_id)
        if user_input is not None:
            problems = check_plugs(user_input[PLUGS], plugs_used_elsewhere)
            if not problems:
                return self.save(user_input)
        shown_values = {**self.current, **(user_input or {})}
        return self.async_show_form(
            step_id="plugs",
            data_schema=self.add_suggested_values_to_schema(
                plugs_section(entities_made_by_virtual_switches(self.hass)), shown_values
            ),
            errors=problems,
            description_placeholders=clash_placeholders(
                shown_values.get(PLUGS, []), plugs_used_elsewhere
            ),
        )

    async def async_step_power_monitoring(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        problems: dict[str, str] = {}
        if user_input is not None:
            problems = check_power_monitoring(
                user_input[POWER_MONITORING], user_input.get(POWER_SENSOR)
            )
            if not problems:
                return self.save(user_input)
        shown_values = {**self.current, **(user_input or {})}
        return self.async_show_form(
            step_id="power_monitoring",
            data_schema=self.add_suggested_values_to_schema(power_monitoring_section(), shown_values),
            errors=problems,
        )

    async def async_step_schedule_switch(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            return self.save(user_input)
        return self.async_show_form(
            step_id="schedule_switch",
            data_schema=self.add_suggested_values_to_schema(schedule_switch_section(), self.current),
        )

    def save(self, changed: dict[str, Any]) -> ConfigFlowResult:
        """Keep every other setting; replace only this section's.

        An optional field left empty is missing from the form's answer, so clear it explicitly
        (e.g. removing the power sensor, or the area)."""
        new_settings = {**self.current, **changed}
        for optional_key in (AREA, POWER_SENSOR):
            if optional_key in self.section_fields(changed) and optional_key not in changed:
                new_settings.pop(optional_key, None)
        return self.async_create_entry(data=new_settings)

    @staticmethod
    def section_fields(changed: dict[str, Any]) -> set[str]:
        """Which optional fields belong to the section that was just saved."""
        if NAME in changed:
            return {AREA}
        if POWER_MONITORING in changed:
            return {POWER_SENSOR}
        return set()
