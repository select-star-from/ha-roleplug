"""The "Edit setup" form: a menu of sections; change one, the others stay as they are.

WHAT THIS DOES
    Opened by Reconfigure on a virtual switch (RolePlug's page, or the device page).
    Opens on a menu showing a one-line summary of each section. Picking one
    shows just that section, checked by setup_checks.py. Saving stores the new
    settings in the switch's sub-entry; __init__.py then restarts the switches with them.
    "Show as" isn't offered: changing it would change the entity id.
"""

from typing import Any

from homeassistant.config_entries import ConfigSubentry, SubentryFlowResult
from homeassistant.helpers import entity_registry

from .assign_choices import check_tree, only_existing, switches_that_fit
from .device import current_area_of_device, move_device_to_area
from .device_contents import (
    AUTOMATIC_SCHEDULE,
    ENTITY_PLATFORM_OF,
    THE_SWITCH,
    platform_of_the_switch,
    unique_id_for,
)
from .form_sections import (
    basics_section,
    blocker_placeholders,
    how_to_fix_it_field,
    plugs_section,
    power_section,
    schedule_switch_section,
    shared_plugs_section,
    season_section,
    virtual_switches_section,
)
from .other_virtual_switches import (
    name_of,
    names_of_other_switches,
    running_switch_of,
    saved_switches,
    summaries_of_other_switches,
)
from .plug_choices import hidden_from_plug_picker
from .group_members import is_group, plugs_for_sharing
from .plug_sharing import OtherSwitch, switches_sharing_plugs, switches_to_take_out_of_service
from .settings_keys import (
    AREA,
    DEFAULT_SETTINGS,
    DOMAIN,
    ICON,
    IN_SERVICE_BY_DATE,
    IN_SERVICE_FROM,
    IN_SERVICE_UNTIL,
    NAME,
    PLUGS,
    POWER_SENSORS,
    RUNNING_ABOVE_WATTS,
    RUNNING_FOR_SECONDS,
    SCHEDULE_SWITCH,
    SHOWS_ON_WHEN,
    SHOWS_ON_WHEN_ALL_PLUGS_ARE_ON,
    TRACK_ENERGY,
    TRACK_RUNNING,
    VIRTUAL_SWITCHES,
)
from .plug_power_sensors import suggested_power_sensors
from .season_dates import month_and_day
from .setup_checks import check_basics, check_power, check_season_answer, check_shared_plugs

ONE_PLUG = 1
"""With a single plug that isn't a group, "any" and "all" mean the same thing, so the summary leaves it out."""

EDIT_SETUP_MENU = "reconfigure"
"""The first step, named by Home Assistant: Reconfigure opens it."""
SECTIONS = ["basics", "plugs", "virtual_switches", "power", "schedule_switch", "season"]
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
SENSOR_SEPARATOR = ", "
POWER_OFF = "off"
SCHEDULE_SWITCH_ADDED = "added"
SCHEDULE_PLATFORM = ENTITY_PLATFORM_OF[AUTOMATIC_SCHEDULE]
RUNNING_SUMMARY = "running above {watts:g} W for {seconds:g} s"
ENERGY_SUMMARY = "energy use"
AND = " and "
FROM_SENSORS = ", from {sensors}"
SEASON_SUMMARY = "{starts} to {ends}"
SEASON_FROM_ONLY = "from {starts}"
SEASON_UNTIL_ONLY = "until {ends}"
SEASON_OFF = "off"
MONTH_NAMES = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
SHOWN_YEAR = "2028-"
"""A leap year, so a saved February 29 can be shown in the date picker too."""
YEAR_AND_DASH = len(SHOWN_YEAR)
"""A date picker answers "2026-12-01"; only "12-01" is kept, so the year and its dash go."""


class EditSetupSteps:
    """The Edit setup steps of the virtual switch form (config_flow.py puts it together)."""

    @property
    def subentry(self) -> ConfigSubentry:
        """The virtual switch being edited, as saved."""
        return self._get_reconfigure_subentry()

    @property
    def switch_id(self) -> str:
        return self.subentry.subentry_id

    @property
    def device_address(self) -> tuple[str, str]:
        """(RolePlug entry, switch): where to find this switch's device."""
        return self._get_entry().entry_id, self.switch_id

    @property
    def current(self) -> dict[str, Any]:
        """The settings as saved now, with defaults for anything missing."""
        return {**DEFAULT_SETTINGS, **self.subentry.data}

    # ── The menu ──────────────────────────────────────────────────────────
    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Show the menu, with the current value of each section as its summary."""
        sections = SECTIONS + ([SHARED_PLUGS] if self.switches_sharing_my_plugs() else [])
        return self.async_show_menu(
            step_id=EDIT_SETUP_MENU, menu_options=sections, description_placeholders=self.summaries()
        )

    def switches_sharing_my_plugs(self) -> list[OtherSwitch]:
        return switches_sharing_plugs(
            plugs_for_sharing(self.hass, self.current.get(PLUGS, [])),
            summaries_of_other_switches(self.hass, self.switch_id),
        )

    def me_and_switches_sharing_my_plugs(self) -> list[OtherSwitch]:
        """This switch first, then every switch sharing a plug with it."""
        me = running_switch_of(self.hass, self.switch_id)
        myself = OtherSwitch(
            switch_id=self.switch_id,
            name=self.current.get(NAME, self.subentry.title),
            plugs=plugs_for_sharing(self.hass, self.current.get(PLUGS, [])),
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

    def assigned_switches_summary(self) -> str:
        names = {saved.subentry_id: name_of(saved) for saved in saved_switches(self.hass)}
        assigned = [names[each] for each in self.current.get(VIRTUAL_SWITCHES, []) if each in names]
        return SUMMARY_SEPARATOR.join(assigned) or NOTHING

    def summaries(self) -> dict[str, str]:
        settings = self.current
        plugs = settings.get(PLUGS, [])
        shows_on = (
            ON_WHEN_ALL_ARE_ON
            if settings[SHOWS_ON_WHEN] == SHOWS_ON_WHEN_ALL_PLUGS_ARE_ON
            else ON_WHEN_ANY_IS_ON
        )
        power = self.power_summary(settings)
        return {
            "name": settings.get(NAME, self.subentry.title),
            "plugs": (SUMMARY_SEPARATOR.join(plugs) or NOTHING) + (shows_on if len(plugs) > ONE_PLUG or any(is_group(self.hass, plug) for plug in plugs) else ""),
            "virtual_switches": self.assigned_switches_summary(),
            "power": power,
            "schedule_switch": SCHEDULE_SWITCH_ADDED if settings[SCHEDULE_SWITCH] else NOTHING,
            "shared_plugs": self.shared_plugs_summary(),
            "season": self.season_summary(settings),
        }

    @staticmethod
    def season_summary(settings: dict[str, Any]) -> str:
        """"Dec 1 to Jan 6", or "off"."""
        starts, ends = settings.get(IN_SERVICE_FROM), settings.get(IN_SERVICE_UNTIL)
        if not starts and not ends:
            return SEASON_OFF

        def shown(saved: str) -> str:
            month, day = month_and_day(saved)
            return f"{MONTH_NAMES[month - 1]} {day}"

        if starts and ends:
            return SEASON_SUMMARY.format(starts=shown(starts), ends=shown(ends))
        return SEASON_FROM_ONLY.format(starts=shown(starts)) if starts else SEASON_UNTIL_ONLY.format(ends=shown(ends))

    @staticmethod
    def power_summary(settings: dict[str, Any]) -> str:
        """"running above 20 W for 5 s and energy use, from sensor.plug_04_power, sensor.plug_05_power",
        or "off"."""
        tracked = []
        if settings[TRACK_RUNNING]:
            tracked.append(
                RUNNING_SUMMARY.format(
                    watts=settings[RUNNING_ABOVE_WATTS], seconds=settings[RUNNING_FOR_SECONDS]
                )
            )
        if settings[TRACK_ENERGY]:
            tracked.append(ENERGY_SUMMARY)
        if not tracked:
            return POWER_OFF
        sensors = SENSOR_SEPARATOR.join(settings.get(POWER_SENSORS) or []) or NO_SENSOR_YET
        return AND.join(tracked) + FROM_SENSORS.format(sensors=sensors)

    # ── The sections ──────────────────────────────────────────────────────
    async def async_step_basics(self, user_input: dict[str, Any] | None = None) -> SubentryFlowResult:
        problems: dict[str, str] = {}
        if user_input is not None:
            user_input[NAME] = user_input[NAME].strip()
            problems = check_basics(
                user_input[NAME], names_of_other_switches(self.hass, self.switch_id)
            )
            if not problems:
                # The device page may have moved the device; only move it if the form's area changed.
                if user_input.get(AREA) != current_area_of_device(self.hass, *self.device_address):
                    move_device_to_area(self.hass, *self.device_address, user_input.get(AREA))
                return self.save(user_input)
        shown_values = {
            **self.current,
            AREA: current_area_of_device(self.hass, *self.device_address),
            **(user_input or {}),
        }
        return self.async_show_form(
            step_id="basics",
            data_schema=self.add_suggested_values_to_schema(
                basics_section(can_choose_show_as=False), shown_values
            ),
            errors=problems,
        )

    async def async_step_plugs(self, user_input: dict[str, Any] | None = None) -> SubentryFlowResult:
        problems: dict[str, str] = {}
        others = summaries_of_other_switches(self.hass, self.switch_id)
        me = running_switch_of(self.hass, self.switch_id)
        my_name = self.current.get(NAME, self.subentry.title)
        fix_choices: dict[str, str] = {}
        in_tree = None
        if user_input is not None:
            chosen_fix = user_input.pop(HOW_TO_FIX_IT, None)
            user_input = {PLUGS: [], **user_input}
            real_plugs = plugs_for_sharing(self.hass, user_input[PLUGS])
            in_tree = check_tree(
                self.hass, self.switch_id, my_name, user_input[PLUGS],
                only_existing(self.hass, self.current.get(VIRTUAL_SWITCHES, [])),
            ) if set(user_input[PLUGS]) != set(self.current.get(PLUGS, [])) else None
            problems = (
                {in_tree.field: in_tree.problem}
                if in_tree
                else check_shared_plugs(real_plugs, bool(me and me.in_service), others)
            )
            standing_in_the_way = switches_to_take_out_of_service(real_plugs, others)
            if problems and not in_tree and chosen_fix and me:
                # The user picked how to fix the clash: apply it, then save the plugs as chosen.
                self.apply_fix(chosen_fix, me, standing_in_the_way)
                problems = {}
            if not problems:
                return self.save(user_input)
            if standing_in_the_way and not in_tree:
                fix_choices = {
                    TAKE_THIS_SWITCH_OUT: TAKE_OUT_OF_SERVICE_LABEL.format(names=my_name),
                    TAKE_THE_OTHER_SWITCHES_OUT: TAKE_OUT_OF_SERVICE_LABEL.format(
                        names=NAMES_SEPARATOR.join(other.name for other in standing_in_the_way)
                    ),
                }
        shown_values = {**self.current, **(user_input or {})}
        fields = plugs_section(hidden_from_plug_picker(self.hass, keep=self.current.get(PLUGS, [])))
        if fix_choices:
            fields = fields.extend(how_to_fix_it_field(HOW_TO_FIX_IT, fix_choices).schema)
        return self.async_show_form(
            step_id="plugs",
            data_schema=self.add_suggested_values_to_schema(fields, shown_values),
            errors=problems,
            description_placeholders={
                **blocker_placeholders(
                    plugs_for_sharing(self.hass, shown_values.get(PLUGS, [])), others, shown_values.get(NAME, self.subentry.title)
                ),
                **(in_tree.words if in_tree else {}),
            },
        )

    async def async_step_virtual_switches(self, user_input: dict[str, Any] | None = None) -> SubentryFlowResult:
        """Only switches that fit are offered: a form can't gray one out and say why."""
        problems: dict[str, str] = {}
        in_tree = None
        name = self.current.get(NAME, self.subentry.title)
        assigned = only_existing(self.hass, self.current.get(VIRTUAL_SWITCHES, []))
        if user_input is not None:
            chosen = only_existing(self.hass, user_input.get(VIRTUAL_SWITCHES, []))
            in_tree = check_tree(self.hass, self.switch_id, name, self.current.get(PLUGS, []), chosen)
            if in_tree is None:
                return self.save({VIRTUAL_SWITCHES: chosen})
            problems = {VIRTUAL_SWITCHES: in_tree.problem}
            assigned = chosen
        saved = only_existing(self.hass, self.current.get(VIRTUAL_SWITCHES, []))
        choices = switches_that_fit(self.hass, self.switch_id, self.current.get(PLUGS, []), saved)
        return self.async_show_form(
            step_id="virtual_switches",
            data_schema=self.add_suggested_values_to_schema(virtual_switches_section(choices), {VIRTUAL_SWITCHES: assigned}),
            errors=problems,
            description_placeholders={"name": name, "plug": "", "other": "", **(in_tree.words if in_tree else {})},
        )

    def apply_fix(self, chosen_fix: str, me, standing_in_the_way: list[OtherSwitch]) -> None:
        """Take this switch out of service, or the in-service switches it clashes with."""
        if chosen_fix == TAKE_THIS_SWITCH_OUT:
            me.set_in_service(False)
            return
        for other in standing_in_the_way:
            other_switch = running_switch_of(self.hass, other.switch_id)
            if other_switch:
                other_switch.set_in_service(False)

    async def async_step_power(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        problems: dict[str, str] = {}
        if user_input is not None:
            problems = check_power(
                user_input[TRACK_RUNNING], user_input[TRACK_ENERGY], user_input.get(POWER_SENSORS)
            )
            if not problems:
                return self.save(user_input)
        shown_values = {**suggested_power_sensors(self.hass, self.current[PLUGS]), **self.current, **(user_input or {})}
        return self.async_show_form(
            step_id="power",
            data_schema=self.add_suggested_values_to_schema(power_section(), shown_values),
            errors=problems,
        )

    async def async_step_schedule_switch(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        if user_input is not None:
            return self.save(user_input)
        return self.async_show_form(
            step_id="schedule_switch",
            data_schema=self.add_suggested_values_to_schema(schedule_switch_section(), self.current),
            description_placeholders={
                "name": self.current.get(NAME, self.subentry.title),
                "schedule_entity": self.schedule_entity_id(),
            },
        )

    async def async_step_season(self, user_input: dict[str, Any] | None = None) -> SubentryFlowResult:
        """In service by date. The date pickers give a year too; only the month and day are kept."""
        problems: dict[str, str] = {}
        current = self.current
        if user_input is not None:
            by_date = user_input[IN_SERVICE_BY_DATE]
            starts = user_input.get(IN_SERVICE_FROM, "")[YEAR_AND_DASH:] if by_date else ""
            ends = user_input.get(IN_SERVICE_UNTIL, "")[YEAR_AND_DASH:] if by_date else ""
            problems = check_season_answer(by_date, starts, ends)
            if not problems:
                new_settings = {key: value for key, value in current.items() if key not in (IN_SERVICE_FROM, IN_SERVICE_UNTIL)}
                new_settings.update({key: day for key, day in ((IN_SERVICE_FROM, starts), (IN_SERVICE_UNTIL, ends)) if day})
                return self.async_update_and_abort(
                    self._get_entry(), self.subentry, title=new_settings[NAME], data=new_settings
                )
        shown = {IN_SERVICE_BY_DATE: bool(current.get(IN_SERVICE_FROM) or current.get(IN_SERVICE_UNTIL))}
        for key in (IN_SERVICE_FROM, IN_SERVICE_UNTIL):
            if current.get(key):
                shown[key] = SHOWN_YEAR + current[key]
        return self.async_show_form(
            step_id="season",
            data_schema=self.add_suggested_values_to_schema(season_section(), {**shown, **(user_input or {})}),
            description_placeholders={"name": current.get(NAME, self.subentry.title)},
            errors=problems,
        )

    def schedule_entity_id(self) -> str:
        """The Automatic schedule switch's entity id: as registered if it exists, otherwise what
        it will be, next to the switch's own ("light.porch_lights" -> switch.porch_lights_automatic_schedule)."""
        entities = entity_registry.async_get(self.hass)
        existing = entities.async_get_entity_id(
            SCHEDULE_PLATFORM, DOMAIN, unique_id_for(self.switch_id, AUTOMATIC_SCHEDULE)
        )
        if existing:
            return existing
        the_switch = entities.async_get_entity_id(
            platform_of_the_switch(self.current), DOMAIN, unique_id_for(self.switch_id, THE_SWITCH)
        )
        object_id = the_switch.split(".", 1)[1] if the_switch else NOTHING
        return f"{SCHEDULE_PLATFORM}.{object_id}_{AUTOMATIC_SCHEDULE}"

    async def async_step_shared_plugs(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Choose which of the switches sharing these plugs is in service. The swap happens in one go:
        the chosen one is put in service and the others sharing its plugs are taken out."""
        everyone = self.me_and_switches_sharing_my_plugs()
        if user_input is not None:
            chosen = user_input[WHICH_IS_IN_SERVICE]
            for switch in everyone:
                running = running_switch_of(self.hass, switch.switch_id)
                if running and chosen == NONE_IN_SERVICE:
                    running.set_in_service(False)
                elif running and switch.switch_id == chosen:
                    running.put_in_service()
            return self.save({})

        choices = {switch.switch_id: switch.name for switch in everyone}
        choices[NONE_IN_SERVICE] = NONE_IN_SERVICE_LABEL
        in_service_now = next((s.switch_id for s in everyone if s.in_service), NONE_IN_SERVICE)
        return self.async_show_form(
            step_id=SHARED_PLUGS,
            data_schema=self.add_suggested_values_to_schema(
                shared_plugs_section(WHICH_IS_IN_SERVICE, choices),
                {WHICH_IS_IN_SERVICE: in_service_now},
            ),
            description_placeholders={"switches": self.shared_plugs_summary()},
        )

    def save(self, changed: dict[str, Any]) -> SubentryFlowResult:
        """Keep every other setting; replace only this section's. The name is also the title
        shown on RolePlug's page. Saving nothing new restarts nothing.

        An optional field left empty is missing from the form's answer (or, for a list, empty),
        so clear it explicitly (e.g. removing every power sensor, or the area)."""
        new_settings = {**self.current, **changed}
        for optional_key in (AREA, ICON, POWER_SENSORS):
            if optional_key in self.section_fields(changed) and not changed.get(optional_key):
                new_settings.pop(optional_key, None)
        return self.async_update_and_abort(
            self._get_entry(), self.subentry, title=new_settings[NAME], data=new_settings
        )

    @staticmethod
    def section_fields(changed: dict[str, Any]) -> set[str]:
        """Which optional fields belong to the section that was just saved."""
        if NAME in changed:
            return {AREA, ICON}
        if TRACK_RUNNING in changed:
            return {POWER_SENSORS}
        return set()
