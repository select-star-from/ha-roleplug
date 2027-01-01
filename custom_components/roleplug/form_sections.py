"""The fields of each form section, shared by the Add and Edit forms.

WHAT THIS DOES
    Builds the four sections (Basics, Plugs, Power monitoring, Schedule switch)
    out of Home Assistant's standard pickers. Add and Edit both use these, so the
    same setting always looks and behaves the same. Labels, hints and errors are
    in strings.json, under the same names.
"""

from collections.abc import Sequence
from typing import Any

import probatio as vol
from homeassistant.components.sensor import SensorDeviceClass
from homeassistant.const import UnitOfPower, UnitOfTime
from homeassistant.helpers.selector import (
    AreaSelector,
    BooleanSelector,
    DateSelector,
    EntitySelector,
    EntitySelectorConfig,
    IconSelector,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectOptionDict,
    Selector,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
)

from .plug_sharing import OtherSwitch, find_switch_holding_a_shared_plug
from .settings_keys import (
    AREA,
    DEFAULT_STOPPED_FOR_SECONDS,
    HIGHEST_RUNNING_ABOVE_WATTS,
    HIGHEST_RUNNING_FOR_SECONDS,
    HIGHEST_STOPPED_FOR_SECONDS,
    ICON,
    IN_SERVICE_BY_DATE,
    IN_SERVICE_FROM,
    IN_SERVICE_UNTIL,
    LOWEST_RUNNING_ABOVE_WATTS,
    LOWEST_RUNNING_FOR_SECONDS,
    LOWEST_STOPPED_FOR_SECONDS,
    NAME,
    PLUGS,
    POWER_SENSORS,
    RUNNING_ABOVE_WATTS,
    RUNNING_FOR_SECONDS,
    SCHEDULE_SWITCH,
    SHOW_AS,
    SHOW_AS_CHOICES,
    SHOWS_ON_WHEN,
    SHOWS_ON_WHEN_CHOICES,
    STOPPED_FOR_SECONDS,
    SWITCHABLE_PLUG_DOMAINS,
    TRACK_ENERGY,
    TRACK_RUNNING,
    VIRTUAL_SWITCHES,
    WARN_OFFLINE_AFTER,
    WARN_OFFLINE_CHOICES,
)

WHOLE_NUMBERS = 1
NO_BLOCKER = {"plug": "", "other_switch": "", "this_switch": ""}


def blocker_placeholders(
    plugs: list[str], others: list[OtherSwitch], this_switch: str
) -> dict[str, str]:
    """Fill in the "{plug} is also used by {other_switch}…" error message."""
    found = find_switch_holding_a_shared_plug(plugs, others)
    if not found:
        return NO_BLOCKER
    plug, other = found
    return {"plug": plug, "other_switch": other.name, "this_switch": this_switch}


def choice_buttons(choices: list[str], translation_key: str) -> SelectSelector:
    """A row of buttons; the words for each choice come from strings.json "selector"."""
    return SelectSelector(
        SelectSelectorConfig(
            options=choices, translation_key=translation_key, mode=SelectSelectorMode.LIST
        )
    )


def basics_section(can_choose_show_as: bool) -> vol.Schema:
    """Name, Switch or Light, Area, Icon. "Show as" is only offered when adding: changing it later
    would change the entity id and break automations."""
    fields: dict[vol.Marker, Selector[Any]] = {vol.Required(NAME): TextSelector()}
    if can_choose_show_as:
        fields[vol.Required(SHOW_AS)] = choice_buttons(SHOW_AS_CHOICES, SHOW_AS)
    fields[vol.Optional(AREA)] = AreaSelector()
    fields[vol.Optional(ICON)] = IconSelector()
    return vol.Schema(fields)


def plugs_section(hide_these_entities: list[str]) -> vol.Schema:
    """The real switches behind this one, and when it shows as on."""
    return vol.Schema(
        {
            vol.Optional(PLUGS, default=[]): EntitySelector(  # none yet is fine: it shows Unavailable
                EntitySelectorConfig(
                    domain=SWITCHABLE_PLUG_DOMAINS,
                    multiple=True,
                    exclude_entities=hide_these_entities,
                )
            ),
            vol.Required(SHOWS_ON_WHEN): choice_buttons(SHOWS_ON_WHEN_CHOICES, SHOWS_ON_WHEN),
        }
    )


def power_section(not_offered: Sequence[str] = ()) -> vol.Schema:
    """Running and energy use, both read from the plugs' power sensors added together.
    not_offered: the Power entities that count this switch itself (group_power.py)."""
    return vol.Schema(
        {
            vol.Optional(POWER_SENSORS): EntitySelector(
                EntitySelectorConfig(
                    domain="sensor", device_class=SensorDeviceClass.POWER, multiple=True, exclude_entities=list(not_offered)
                )
            ),
            vol.Required(TRACK_RUNNING): BooleanSelector(),
            vol.Required(RUNNING_ABOVE_WATTS): NumberSelector(
                NumberSelectorConfig(
                    min=LOWEST_RUNNING_ABOVE_WATTS,
                    max=HIGHEST_RUNNING_ABOVE_WATTS,
                    step=WHOLE_NUMBERS,
                    unit_of_measurement=UnitOfPower.WATT,
                    mode=NumberSelectorMode.BOX,
                )
            ),
            vol.Required(RUNNING_FOR_SECONDS): NumberSelector(
                NumberSelectorConfig(
                    min=LOWEST_RUNNING_FOR_SECONDS,
                    max=HIGHEST_RUNNING_FOR_SECONDS,
                    step=WHOLE_NUMBERS,
                    unit_of_measurement=UnitOfTime.SECONDS,
                    mode=NumberSelectorMode.BOX,
                )
            ),
            vol.Optional(STOPPED_FOR_SECONDS, default=DEFAULT_STOPPED_FOR_SECONDS): NumberSelector(
                NumberSelectorConfig(
                    min=LOWEST_STOPPED_FOR_SECONDS,
                    max=HIGHEST_STOPPED_FOR_SECONDS,
                    step=WHOLE_NUMBERS,
                    unit_of_measurement=UnitOfTime.SECONDS,
                    mode=NumberSelectorMode.BOX,
                )
            ),
            vol.Required(TRACK_ENERGY): BooleanSelector(),
        }
    )


def schedule_switch_section() -> vol.Schema:
    """Whether to add the "Automatic schedule" switch."""
    return vol.Schema({vol.Required(SCHEDULE_SWITCH): BooleanSelector()})


def season_section() -> vol.Schema:
    """In service dates: on or off, and the two dates. Only the month and day are kept."""
    return vol.Schema(
        {
            vol.Required(IN_SERVICE_BY_DATE): BooleanSelector(),
            vol.Optional(IN_SERVICE_FROM): DateSelector(),
            vol.Optional(IN_SERVICE_UNTIL): DateSelector(),
        }
    )


def offline_section() -> vol.Schema:
    """How long a plug may be offline before there's a warning (offline_watch.py)."""
    return vol.Schema({vol.Required(WARN_OFFLINE_AFTER): choice_buttons(WARN_OFFLINE_CHOICES, WARN_OFFLINE_AFTER)})


def extras_section() -> vol.Schema:
    """The Add form's last step: running, energy use and the schedule switch together."""
    return power_section().extend(schedule_switch_section().schema)


def shared_plugs_section(field: str, choices: dict[str, str]) -> vol.Schema:
    """Pick which of the switches sharing these plugs is in service. {value: label}, shown as buttons."""
    return vol.Schema(
        {
            vol.Required(field): SelectSelector(
                SelectSelectorConfig(
                    options=[SelectOptionDict(value=value, label=label) for value, label in choices.items()],
                    mode=SelectSelectorMode.LIST,
                )
            )
        }
    )


def virtual_switches_section(choices: dict[str, str]) -> vol.Schema:
    """Other virtual switches assigned to this one. {switch id: name}, any number of them."""
    return vol.Schema(
        {
            vol.Optional(VIRTUAL_SWITCHES): SelectSelector(
                SelectSelectorConfig(
                    options=[SelectOptionDict(value=value, label=label) for value, label in choices.items()],
                    mode=SelectSelectorMode.LIST,
                    multiple=True,
                )
            )
        }
    )


def how_to_fix_it_field(field: str, choices: dict[str, str]) -> vol.Schema:
    """Shown under the plugs only when they clash with another in-service switch:
    pick a fix and save, without leaving the form. {value: label}."""
    return vol.Schema(
        {
            vol.Optional(field): SelectSelector(
                SelectSelectorConfig(
                    options=[SelectOptionDict(value=value, label=label) for value, label in choices.items()],
                    mode=SelectSelectorMode.LIST,
                )
            )
        }
    )
