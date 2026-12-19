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
    blocker_placeholders,
    how_to_fix_it_field,
    plugs_section,
    power_monitoring_section,
    schedule_switch_section,
    shared_plugs_section,
)
from .other_virtual_switches import (
    entities_made_by_virtual_switches,
    names_of_other_switches,
    running_switch_of,
    summaries_of_other_switches,
)
from .plug_sharing import OtherSwitch, switches_sharing_plugs, switches_to_take_out_of_service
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
from .setup_checks import check_basics, check_plugs, check_power_monitoring, check_shared_plugs

ONE_PLUG = 1
"""With a single plug, "any" and "all" mean the same thing, so the summary leaves it out."""

SECTIONS = ["basics", "plugs", "power_monitoring", "schedule_switch"]
"""Menu order. Each name is also a step below and a label in strings.json."""
SHARED_PLUGS = "shared_plugs"
"""Extra menu section, shown only when another switch shares one of this switch's plugs."""

WHICH_IS_IN_SERVICE = "in_service"
"""The Shared plugs section's one field: which switch should be in service."""
NONE_IN_SERVICE = "none"
NONE_IN_SERVICE_LABEL = "None of them (all out of service)"
IN_SERVICE_MARK = " (in service)"
NOT_SHARED = "not shared"

HOW_TO_FIX_IT = "how_to_fix_it"
"""Plugs section, only when the new plugs clash with another in-service switch: pick a fix and save."""
TAKE_THIS_SWITCH_OUT = "take_this_switch_out_of_service"
TAKE_THE_OTHER_SWITCHES_OUT = "take_the_other_switches_out_of_service"
TAKE_OUT_OF_SERVICE_LABEL = "Take {names} out of service"
NAMES_SEPARATOR = " and "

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
        sections = SECTIONS + ([SHARED_PLUGS] if self.switches_sharing_my_plugs() else [])
        return self.async_show_menu(
            step_id="init", menu_options=sections, description_placeholders=self.summaries()
        )

    def switches_sharing_my_plugs(self) -> list[OtherSwitch]:
        return switches_sharing_plugs(
            self.current.get(PLUGS, []),
            summaries_of_other_switches(self.hass, self.config_entry.entry_id),
        )

    def me_and_switches_sharing_my_plugs(self) -> list[OtherSwitch]:
        """This switch first, then every switch sharing a plug with it."""
        me = running_switch_of(self.hass, self.config_entry.entry_id)
        myself = OtherSwitch(
            entry_id=self.config_entry.entry_id,
            name=self.current.get(NAME, self.config_entry.title),
            plugs=list(self.current.get(PLUGS, [])),
            in_service=bool(me and me.in_service),
        )
        return [myself, *self.switches_sharing_my_plugs()]

    def shared_plugs_summary(self) -> str:
        if not self.switches_sharing_my_plugs():
            return NOT_SHARED
        return SUMMARY_SEPARATOR.join(
            switch.name + (IN_SERVICE_MARK if switch.in_service else "")
            for switch in self.me_and_switches_sharing_my_plugs()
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
            "shared_plugs": self.shared_plugs_summary(),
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
        others = summaries_of_other_switches(self.hass, self.config_entry.entry_id)
        me = running_switch_of(self.hass, self.config_entry.entry_id)
        my_name = self.current.get(NAME, self.config_entry.title)
        fix_choices: dict[str, str] = {}
        if user_input is not None:
            chosen_fix = user_input.pop(HOW_TO_FIX_IT, None)
            problems = check_plugs(user_input[PLUGS]) or check_shared_plugs(
                user_input[PLUGS], bool(me and me.in_service), others
            )
            standing_in_the_way = switches_to_take_out_of_service(user_input[PLUGS], others)
            if problems and chosen_fix and me:
                # The user picked how to fix the clash: apply it, then save the plugs as chosen.
                self.apply_fix(chosen_fix, me, standing_in_the_way)
                problems = {}
            if not problems:
                return self.save(user_input)
            if standing_in_the_way:
                fix_choices = {
                    TAKE_THIS_SWITCH_OUT: TAKE_OUT_OF_SERVICE_LABEL.format(names=my_name),
                    TAKE_THE_OTHER_SWITCHES_OUT: TAKE_OUT_OF_SERVICE_LABEL.format(
                        names=NAMES_SEPARATOR.join(other.name for other in standing_in_the_way)
                    ),
                }
        shown_values = {**self.current, **(user_input or {})}
        fields = plugs_section(entities_made_by_virtual_switches(self.hass))
        if fix_choices:
            fields = fields.extend(how_to_fix_it_field(HOW_TO_FIX_IT, fix_choices).schema)
        return self.async_show_form(
            step_id="plugs",
            data_schema=self.add_suggested_values_to_schema(fields, shown_values),
            errors=problems,
            description_placeholders=blocker_placeholders(
                shown_values.get(PLUGS, []), others, shown_values.get(NAME, self.config_entry.title)
            ),
        )

    def apply_fix(self, chosen_fix: str, me, standing_in_the_way: list[OtherSwitch]) -> None:
        """Take this switch out of service, or the in-service switches it clashes with."""
        if chosen_fix == TAKE_THIS_SWITCH_OUT:
            me.set_in_service(False)
            return
        for other in standing_in_the_way:
            other_switch = running_switch_of(self.hass, other.entry_id)
            if other_switch:
                other_switch.set_in_service(False)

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

    async def async_step_shared_plugs(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Choose which of the switches sharing these plugs is in service. The swap happens in one go:
        the chosen one is put in service and the others sharing its plugs are taken out."""
        everyone = self.me_and_switches_sharing_my_plugs()
        if user_input is not None:
            chosen = user_input[WHICH_IS_IN_SERVICE]
            for switch in everyone:
                running = running_switch_of(self.hass, switch.entry_id)
                if running and chosen == NONE_IN_SERVICE:
                    running.set_in_service(False)
                elif running and switch.entry_id == chosen:
                    running.put_in_service()
            return self.async_create_entry(data=self.current)

        choices = {switch.entry_id: switch.name for switch in everyone}
        choices[NONE_IN_SERVICE] = NONE_IN_SERVICE_LABEL
        in_service_now = next((s.entry_id for s in everyone if s.in_service), NONE_IN_SERVICE)
        return self.async_show_form(
            step_id=SHARED_PLUGS,
            data_schema=self.add_suggested_values_to_schema(
                shared_plugs_section(WHICH_IS_IN_SERVICE, choices),
                {WHICH_IS_IN_SERVICE: in_service_now},
            ),
            description_placeholders={"switches": self.shared_plugs_summary()},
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
