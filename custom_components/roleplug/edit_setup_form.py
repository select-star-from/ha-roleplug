"""The "Edit setup" form: a menu of sections; change one, the others stay as they are.

WHAT THIS DOES
    Opened by Reconfigure on a virtual switch (RolePlug's page, or the device page).
    Opens on a menu showing a one-line summary of each section. Picking one
    shows just that section. save_switch.py checks and saves it, the same way as
    for the switch's page; __init__.py then restarts the switches with the new settings.
    "Show as" isn't offered: changing it would change the entity id.
"""

from typing import TYPE_CHECKING, Any

from homeassistant.config_entries import (
    ConfigSubentry,
    ConfigSubentryFlow,
    SubentryFlowResult,
)
from homeassistant.helpers import entity_registry

from .assign_choices import only_existing, switches_that_fit
from .device import current_area_of_device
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
    offline_section,
    plugs_section,
    power_section,
    schedule_switch_section,
    season_section,
    shared_plugs_section,
    virtual_switches_section,
)
from .group_members import is_group, plugs_for_sharing
from .group_power import power_from_switches, power_that_counts
from .offline_watch import names_in_words
from .other_virtual_switches import (
    name_of,
    running_switch_of,
    saved_switches,
    summaries_of_other_switches,
)
from .plug_choices import hidden_from_plug_picker, name_of_plug
from .plug_power_sensors import suggested_power_sensors
from .plug_sharing import (
    OtherSwitch,
    switches_sharing_plugs,
    switches_to_take_out_of_service,
)
from .save_switch import NO_PROBLEMS, Problems, save_changes
from .season_dates import month_and_day
from .settings_keys import (
    AREA,
    DEFAULT_SETTINGS,
    DOMAIN,
    ICON,
    IN_SERVICE_BY_DATE,
    IN_SERVICE_FROM,
    IN_SERVICE_UNTIL,
    NAME,
    NEVER,
    PLUGS,
    POWER_SENSORS,
    RUNNING_ABOVE_WATTS,
    RUNNING_FOR_SECONDS,
    SCHEDULE_SWITCH,
    SHOWS_ON_WHEN,
    SHOWS_ON_WHEN_ALL_PLUGS_ARE_ON,
    STOPPED_FOR_SECONDS,
    TRACK_ENERGY,
    TRACK_RUNNING,
    VIRTUAL_SWITCHES,
    WARN_OFFLINE_AFTER,
)
from .setup_checks import PLUG_IS_IN_SERVICE_ELSEWHERE, check_season_answer

if TYPE_CHECKING:
    from .virtual_switch import VirtualSwitch

ONE_PLUG = 1
"""With a single plug that isn't a group, "any" and "all" mean the same thing, so the summary leaves it out."""

EDIT_SETUP_MENU = "reconfigure"
"""The first step, named by Home Assistant: Reconfigure opens it."""
SECTIONS = ["basics", "plugs", "virtual_switches", "power", "schedule_switch", "season", "offline"]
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

# Words used in the menu's one-line summaries.
NOTHING = "none"
SUMMARY_SEPARATOR = ", "
ON_WHEN_ALL_ARE_ON = " (on when all are on)"
ON_WHEN_ANY_IS_ON = " (on when any is on)"
NO_SENSOR_YET = "no sensor yet"
SENSORS_OF_THE_SWITCHES = "the assigned virtual switches"
ALREADY_COUNTED = "\n\nThis total includes the virtual switch {others}. If you add both to the Energy dashboard, set the *Upstream device* of {others} to {name} there."
ALSO_COUNTED = "\n\nThe virtual switch {others} includes this total. If you add both to the Energy dashboard, set the *Upstream device* of {name} to {others} there."
SEVERAL_ALREADY_COUNTED = "\n\nThis total includes the virtual switches {others}. If you add them to the Energy dashboard too, set the *Upstream device* of each to {name} there."
SEVERAL_ALSO_COUNT = "\n\nThe virtual switches {others} include this total. If you add them to the Energy dashboard too, set the *Upstream device* of {name} to one of them there."
"""The Energy dashboard takes only one upstream device."""
ONE_NAME = 1
"""The page says the same (add-switch.js)."""
SENSOR_SEPARATOR = ", "
POWER_OFF = "off"
SCHEDULE_SWITCH_ADDED = "added"
SCHEDULE_PLATFORM = ENTITY_PLATFORM_OF[AUTOMATIC_SCHEDULE]
RUNNING_SUMMARY = "running above {watts:g} W for {seconds:g} s"
STOPPED_SUMMARY = " until it's below that for {seconds:g} s"
ENERGY_SUMMARY = "energy use"
AND = " and "
FROM_SENSORS = ", from {sensors}"
SEASON_SUMMARY = "{starts} to {ends}"
SEASON_FROM_ONLY = "from {starts}"
SEASON_UNTIL_ONLY = "until {ends}"
SEASON_OFF = "off"
OFFLINE_NEVER = "never warn"
OFFLINE_SUMMARY = "warn after {hours} h"
MONTH_NAMES = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
SHOWN_YEAR = "2028-"
"""A leap year, so a saved February 29 can be shown in the date picker too."""
YEAR_AND_DASH = len(SHOWN_YEAR)
"""A date picker answers "2026-12-01"; only "12-01" is kept, so the year and its dash go."""


class EditSetupSteps(ConfigSubentryFlow):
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
            "plugs": (SUMMARY_SEPARATOR.join(name_of_plug(self.hass, plug) for plug in plugs) or NOTHING) + (shows_on if len(plugs) > ONE_PLUG or any(is_group(self.hass, plug) for plug in plugs) else ""),
            "virtual_switches": self.assigned_switches_summary(),
            "power": power,
            "schedule_switch": SCHEDULE_SWITCH_ADDED if settings[SCHEDULE_SWITCH] else NOTHING,
            "shared_plugs": self.shared_plugs_summary(),
            "season": self.season_summary(settings),
            "offline": OFFLINE_NEVER if settings[WARN_OFFLINE_AFTER] == NEVER else OFFLINE_SUMMARY.format(hours=settings[WARN_OFFLINE_AFTER]),
        }

    @staticmethod
    def season_summary(settings: dict[str, Any]) -> str:
        """"Dec 1 to Jan 6", or "off"."""

        def shown(saved: str | None) -> str | None:
            found = month_and_day(saved)
            return f"{MONTH_NAMES[found[0] - 1]} {found[1]}" if found else None

        starts, ends = shown(settings.get(IN_SERVICE_FROM)), shown(settings.get(IN_SERVICE_UNTIL))
        if starts and ends:
            return SEASON_SUMMARY.format(starts=starts, ends=ends)
        if starts:
            return SEASON_FROM_ONLY.format(starts=starts)
        return SEASON_UNTIL_ONLY.format(ends=ends) if ends else SEASON_OFF

    def power_summary(self, settings: dict[str, Any]) -> str:
        """"running above 20 W for 5 s and energy use, from Plug 04 Power, Plug 05 Power",
        or "off"."""
        tracked = []
        if settings[TRACK_RUNNING]:
            tracked.append(
                RUNNING_SUMMARY.format(
                    watts=settings[RUNNING_ABOVE_WATTS], seconds=settings[RUNNING_FOR_SECONDS]
                )
                + (STOPPED_SUMMARY.format(seconds=settings[STOPPED_FOR_SECONDS]) if settings[STOPPED_FOR_SECONDS] else "")
            )
        if settings[TRACK_ENERGY]:
            tracked.append(ENERGY_SUMMARY)
        if not tracked:
            return POWER_OFF
        sources = [*(name_of_plug(self.hass, sensor) for sensor in settings.get(POWER_SENSORS) or []), *([SENSORS_OF_THE_SWITCHES] if settings.get(VIRTUAL_SWITCHES) else [])]
        sensors = SENSOR_SEPARATOR.join(sources) or NO_SENSOR_YET
        return AND.join(tracked) + FROM_SENSORS.format(sensors=sensors)

    # ── The sections ──────────────────────────────────────────────────────
    async def async_step_basics(self, user_input: dict[str, Any] | None = None) -> SubentryFlowResult:
        problems = NO_PROBLEMS
        if user_input is not None:
            problems = self.save({AREA: None, ICON: None, **user_input})
            if not problems:
                return self.close()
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
            errors=problems.by_field,
        )

    async def async_step_plugs(self, user_input: dict[str, Any] | None = None) -> SubentryFlowResult:
        problems = NO_PROBLEMS
        others = summaries_of_other_switches(self.hass, self.switch_id)
        me = running_switch_of(self.hass, self.switch_id)
        my_name = self.current.get(NAME, self.subentry.title)
        fix_choices: dict[str, str] = {}
        if user_input is not None:
            chosen_fix = user_input.pop(HOW_TO_FIX_IT, None)
            user_input = {PLUGS: [], **user_input}
            standing_in_the_way = switches_to_take_out_of_service(
                plugs_for_sharing(self.hass, user_input[PLUGS]), others
            )
            problems = self.save(user_input)
            clash = problems.by_field.get(PLUGS) == PLUG_IS_IN_SERVICE_ELSEWHERE
            if clash and chosen_fix and me:
                # The user picked how to fix the clash: apply it, then save the plugs as chosen.
                self.apply_fix(chosen_fix, me, standing_in_the_way)
                problems = self.save(user_input)
            if not problems:
                return self.close()
            if clash:
                fix_choices = {
                    TAKE_THIS_SWITCH_OUT: TAKE_OUT_OF_SERVICE_LABEL.format(names=my_name),
                    TAKE_THE_OTHER_SWITCHES_OUT: TAKE_OUT_OF_SERVICE_LABEL.format(
                        names=names_in_words([other.name for other in standing_in_the_way])
                    ),
                }
        shown_values = {**self.current, **(user_input or {})}
        fields = plugs_section(hidden_from_plug_picker(self.hass, keep=self.current.get(PLUGS, [])))
        if fix_choices:
            fields = fields.extend(how_to_fix_it_field(HOW_TO_FIX_IT, fix_choices).schema)
        return self.async_show_form(
            step_id="plugs",
            data_schema=self.add_suggested_values_to_schema(fields, shown_values),
            errors=problems.by_field,
            description_placeholders={
                **blocker_placeholders(
                    plugs_for_sharing(self.hass, shown_values.get(PLUGS, [])), others, shown_values.get(NAME, self.subentry.title)
                ),
                **problems.words,
            },
        )

    async def async_step_virtual_switches(self, user_input: dict[str, Any] | None = None) -> SubentryFlowResult:
        """Only switches that fit are offered: a form can't gray one out and say why."""
        problems = NO_PROBLEMS
        name = self.current.get(NAME, self.subentry.title)
        assigned = only_existing(self.hass, self.current.get(VIRTUAL_SWITCHES, []))
        if user_input is not None:
            assigned = only_existing(self.hass, user_input.get(VIRTUAL_SWITCHES, []))
            problems = self.save({VIRTUAL_SWITCHES: assigned})
            if not problems:
                return self.close()
        saved = only_existing(self.hass, self.current.get(VIRTUAL_SWITCHES, []))
        choices = switches_that_fit(self.hass, self.switch_id, self.current.get(PLUGS, []), saved)
        return self.async_show_form(
            step_id="virtual_switches",
            data_schema=self.add_suggested_values_to_schema(virtual_switches_section(choices), {VIRTUAL_SWITCHES: assigned}),
            errors=problems.by_field,
            description_placeholders={"name": name, "plug": "", "other": "", **problems.words},
        )

    def apply_fix(self, chosen_fix: str, me: VirtualSwitch, standing_in_the_way: list[OtherSwitch]) -> None:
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
        problems = NO_PROBLEMS
        if user_input is not None:
            problems = self.save({POWER_SENSORS: None, **user_input})
            if not problems:
                return self.close()
        not_offered = power_that_counts(self.hass, self.switch_id)
        shown_values = {**self.current, **(user_input or {})}
        chosen = [sensor for sensor in shown_values.pop(POWER_SENSORS, None) or [] if sensor not in not_offered]
        if chosen:
            shown_values[POWER_SENSORS] = chosen
        shown_values = {**suggested_power_sensors(self.hass, self.current[PLUGS]), **shown_values}
        return self.async_show_form(
            step_id="power",
            data_schema=self.add_suggested_values_to_schema(power_section(not_offered), shown_values),
            errors=problems.by_field,
            description_placeholders={"already_counted": self.energy_counted_elsewhere()},
        )

    def energy_counted_elsewhere(self) -> str:
        """Which switches in it, and which groups it's in, track the same energy. Empty if none."""
        plugs, virtual_switches = self.current.get(PLUGS, []), self.current.get(VIRTUAL_SWITCHES, [])
        counted = power_from_switches(self.hass, self.switch_id, plugs, virtual_switches)
        name = self.current.get(NAME, self.subentry.title)
        return "".join(
            (one if len(names) == ONE_NAME else several).format(others=names_in_words([f"**{each}**" for each in names]), name=name)
            for one, several, names in (
                (ALREADY_COUNTED, SEVERAL_ALREADY_COUNTED, counted["energy_inside"]),
                (ALSO_COUNTED, SEVERAL_ALSO_COUNT, counted["energy_above"]),
            )
            if names
        )

    async def async_step_schedule_switch(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        if user_input is not None:
            self.save(user_input)  # an on/off has nothing to check
            return self.close()
        return self.async_show_form(
            step_id="schedule_switch",
            data_schema=self.add_suggested_values_to_schema(schedule_switch_section(), self.current),
            description_placeholders={
                "name": self.current.get(NAME, self.subentry.title),
                "schedule_entity": self.schedule_entity_id(),
            },
        )

    async def async_step_season(self, user_input: dict[str, Any] | None = None) -> SubentryFlowResult:
        """In service dates. The date pickers give a year too; only the month and day are kept."""
        problems = NO_PROBLEMS
        current = self.current
        if user_input is not None:
            by_date = user_input[IN_SERVICE_BY_DATE]
            starts = user_input.get(IN_SERVICE_FROM, "")[YEAR_AND_DASH:] if by_date else ""
            ends = user_input.get(IN_SERVICE_UNTIL, "")[YEAR_AND_DASH:] if by_date else ""
            problems = Problems(check_season_answer(by_date, starts, ends)) or self.save(
                {IN_SERVICE_FROM: starts, IN_SERVICE_UNTIL: ends}
            )
            if not problems:
                return self.close()
        shown = {IN_SERVICE_BY_DATE: bool(current.get(IN_SERVICE_FROM) or current.get(IN_SERVICE_UNTIL))}
        for key in (IN_SERVICE_FROM, IN_SERVICE_UNTIL):
            if current.get(key):
                shown[key] = SHOWN_YEAR + current[key]
        return self.async_show_form(
            step_id="season",
            data_schema=self.add_suggested_values_to_schema(season_section(), {**shown, **(user_input or {})}),
            description_placeholders={"name": current.get(NAME, self.subentry.title)},
            errors=problems.by_field,
        )

    async def async_step_offline(self, user_input: dict[str, Any] | None = None) -> SubentryFlowResult:
        if user_input is not None:
            self.save(user_input)  # one of the choices: nothing to check
            return self.close()
        return self.async_show_form(
            step_id="offline",
            data_schema=self.add_suggested_values_to_schema(offline_section(), self.current),
            description_placeholders={"name": self.current.get(NAME, self.subentry.title)},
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
            return self.close()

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

    def save(self, changes: dict[str, Any]) -> Problems:
        """Save one section, keeping every other setting; answers the problems.
        An optional field left empty is missing from the form's answer, so each section
        gives None for its own, which clears it."""
        return save_changes(self.hass, self.subentry, changes)

    def close(self) -> SubentryFlowResult:
        """Everything is saved already: this only closes the form, with Home Assistant's own message."""
        return self.async_update_and_abort(self._get_entry(), self.subentry)
