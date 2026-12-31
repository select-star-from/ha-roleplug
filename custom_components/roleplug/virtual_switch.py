"""One running virtual switch: wires the plugs, the logic and the entities together.

WHAT THIS DOES
    Plugs change   -> plug_tracking tells us -> switch_state decides -> entities update.
                      The real plugs inside a group or an assigned virtual switch are followed,
                      and those themselves too: a group may be edited, a switch put away.
    Switch pressed -> switch_state lists the online plugs -> plug_commands switches them.
    Dimmed         -> the brightness goes along to the plugs that can dim; dimming decides what
                      to show while they get there, and when one is dimmed on its own.
    Power changes  -> power_monitoring adds up the sensors, decides "running" and adds up energy
                      -> entities update.
    Out of service -> every virtual switch in it goes out too, and back in with it. The same for
                      its Automatic schedule. Nothing is remembered: each can still be changed on
                      its own, and the last change wins.
    It holds the state every entity on the device shows, so they always agree.
READS
    The saved settings (its sub-entry of the RolePlug entry), plug and power sensor states.
WRITES
    Plug service calls. Tells the device's entities to refresh.
"""

import logging
import time
from collections.abc import Callable
from datetime import date, datetime
from typing import Any

from homeassistant.components.light import LightServiceArgument
from homeassistant.config_entries import ConfigSubentry
from homeassistant.core import CoreState, HomeAssistant, callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.event import async_call_later
from homeassistant.helpers.start import async_at_started

from .device_contents import entities_this_switch_needs
from .dimming import PlugLight, ShownBrightness
from .group_members import is_group, plugs_for_sharing
from .group_power import power_sensors_to_read
from .loop_guard import first_time_round
from .offline_watch import offline_watch
from .other_virtual_switches import (
    entity_ids_of_switches,
    other_switches,
    running_switch_of,
    running_switches,
    summaries_of_other_switches,
)
from .plug_commands import send_plug_commands
from .plug_lights import lights_among
from .plug_sharing import (
    find_switch_holding_a_shared_plug,
    should_start_in_service,
    switches_to_take_out_of_service,
)
from .plug_tracking import follow_state_changes, read_state_now
from .power_monitoring import (
    EnergyTotal,
    RunningRule,
    add_up_watts,
    read_watts,
    watts_to_count,
)
from .real_plugs import plugs_to_switch, switches_inside
from .season_energy import SeasonEnergy, has_seasons
from .settings_keys import (
    DEFAULT_SETTINGS,
    DOMAIN,
    IN_SERVICE_FROM,
    IN_SERVICE_UNTIL,
    NAME,
    PLUGS,
    POWER_SENSORS,
    RUNNING_ABOVE_WATTS,
    RUNNING_FOR_SECONDS,
    SCHEDULE_SWITCH,
    SHOWS_ON_WHEN,
    STOPPED_FOR_SECONDS,
    TRACK_ENERGY,
    TRACK_RUNNING,
    VIRTUAL_SWITCHES,
)
from .setup_checks import PLUG_IS_IN_SERVICE_ELSEWHERE
from .switch_state import (
    SwitchState,
    every_plug_is_offline,
    plugs_on_and_off,
    plugs_that_can_be_switched,
    plugs_that_dropped_out,
    work_out_switch_state,
)

_LOGGER = logging.getLogger(__name__)


def read_clock() -> float:
    """Seconds on a clock that never jumps (unlike the wall clock at daylight-saving changes)."""
    return time.monotonic()


class VirtualSwitch:
    """Everything one virtual switch knows while Home Assistant is running."""

    def __init__(self, hass: HomeAssistant, roleplug_entry_id: str, saved: ConfigSubentry) -> None:
        self.hass = hass
        self.roleplug_entry_id = roleplug_entry_id
        self.switch_id = saved.subentry_id
        self.settings: dict[str, Any] = {**DEFAULT_SETTINGS, **saved.data}
        self.name: str = self.settings.get(NAME, saved.title)
        self.plugs: list[str] = list(self.settings.get(PLUGS, []))
        """As chosen: plugs, and groups of plugs."""
        self.virtual_switches: list[str] = list(self.settings.get(VIRTUAL_SWITCHES, []))
        """Ids of the virtual switches assigned to this one."""

        self.plug_states: dict[str, str | None] = {}
        """Each real plug behind those, once (real_plugs.py), and its state."""
        self.plug_lights: list[PlugLight] = []
        """Those real plugs that are lights: whether they can dim, and how bright they are."""
        self.brightness: int | None = None
        """What to show, 1 to 255 (dimming.py). None while no plug that can dim is on."""
        self._shown_brightness = ShownBrightness()
        self._stop_waiting_to_settle: Callable[[], None] | None = None
        self._said_plugs_are_offline = False
        self._followed: set[str] = set()
        self._stop_following_plugs: Callable[[], None] | None = None
        # Every switch starts out of service; its In service switch then decides (switch.py):
        # it restores what it was, or a brand-new switch calls start_in_service_if_free().
        # Deciding one at a time means two switches sharing a plug never both come up in service.
        self.in_service = False
        self.automatic_schedule_on = True
        """Automations check this before switching. Restored by its own switch (switch.py)."""

        self.uses_power: bool = bool(self.settings[TRACK_RUNNING] or self.settings[TRACK_ENERGY])
        """Running and Energy both follow the power sensors."""
        self.power_sensors: list[str] = list(self.settings.get(POWER_SENSORS) or [])
        """The ones chosen for this switch."""
        self.sensor_watts: dict[str, float | None] = {}
        """Each power sensor's latest reading; None while it has none. Those of the switches in it too."""
        self._stop_following_power: Callable[[], None] | None = None
        self.watts: float | None = None
        """All the power sensors added together (power_monitoring.add_up_watts)."""
        self.running_rule = RunningRule(
            running_above_watts=float(self.settings[RUNNING_ABOVE_WATTS]),
            running_for_seconds=float(self.settings[RUNNING_FOR_SECONDS]),
            stopped_for_seconds=float(self.settings[STOPPED_FOR_SECONDS]),
        )
        self.energy = EnergyTotal()
        self.season_energy = SeasonEnergy()
        """Counts only when it has a first day (season_energy.py)."""

        self._entities_to_refresh: list[Callable[[], None]] = []
        self._stop_waiting_to_recheck_running: Callable[[], None] | None = None

    @property
    def assigned(self) -> list[str]:
        """Entity ids of everything assigned: the plugs, then the virtual switches. Looked up each
        time, as a switch's entity id can be changed by hand."""
        return [*self.plugs, *entity_ids_of_switches(self.hass, self.virtual_switches)]

    @property
    def entities_needed(self) -> dict[str, str]:
        """{entity key: platform}: what its device should hold (device_contents.py)."""
        return entities_this_switch_needs(self.settings, any(is_group(self.hass, plug) for plug in self.plugs))

    # ── What the entities show ────────────────────────────────────────────
    @property
    def state(self) -> SwitchState:
        """On, off or unavailable, from the plugs. See switch_state.py."""
        return work_out_switch_state(
            self.plug_states, self.settings[SHOWS_ON_WHEN], self.in_service
        )

    @property
    def plugs_on_and_off(self) -> tuple[list[str], list[str]]:
        """Its real plugs that are on, and those that are off."""
        return plugs_on_and_off(self.plug_states, self.in_service)

    @property
    def plugs_offline(self) -> list[str]:
        """Out of service: none, as nobody expects them online."""
        return plugs_that_dropped_out(self.plug_states) if self.in_service else []

    @property
    def can_dim(self) -> bool:
        return any(light.can_dim for light in self.plug_lights)

    @property
    def can_fade(self) -> bool:
        return any(light.can_fade for light in self.plug_lights)

    @property
    def running(self) -> bool:
        """Running, by the rule in power_monitoring.py."""
        return self.running_rule.is_running(read_clock())

    # ── Start and stop ────────────────────────────────────────────────────
    def start(self) -> Callable[[], None]:
        """Read every plug and power sensor now, then follow them. Returns a stop function."""
        self._find_and_read_plugs()
        self.find_power_sensors()
        stop_waiting_for_start = async_at_started(self.hass, self._log_plugs_offline_or_back)

        def stop() -> None:
            stop_waiting_for_start()
            if self._stop_following_plugs:
                self._stop_following_plugs()
            if self._stop_following_power:
                self._stop_following_power()
            self._stop_running_recheck()
            self._stop_settling()

        return stop

    # ── Listening to the plugs and the power sensors ──────────────────────
    @callback
    def _plug_changed(self, _entity_id: str, _new_state: str | None) -> None:
        self._find_and_read_plugs()
        self._log_plugs_offline_or_back()
        offline_watch(self.hass).look_again()
        self.find_power_sensors()  # a group may have been edited
        self.refresh_entities()

    @callback
    def _log_plugs_offline_or_back(self, _hass: HomeAssistant | None = None) -> None:
        """Once when the last plug drops out, and once when one is back. Not while Home Assistant
        starts, when plugs load one by one, nor out of service, when nobody expects them online."""
        if self.hass.state is not CoreState.running:
            return
        offline = self.in_service and every_plug_is_offline(self.plug_states)
        if offline and not self._said_plugs_are_offline:
            _LOGGER.info("%s is unavailable: all its plugs are offline (%s)", self.name, ", ".join(self.plug_states))
        elif self._said_plugs_are_offline and self.state is not SwitchState.UNAVAILABLE:
            _LOGGER.info("%s is available again: a plug is back online", self.name)
        self._said_plugs_are_offline = offline

    def _find_and_read_plugs(self) -> None:
        """Looked up again every time, as a group can be edited, load later than RolePlug, or hold a
        virtual switch that goes in or out of service. It only reads memory, so it costs next to nothing."""
        found = plugs_to_switch(self.hass, self.assigned)
        self.plug_states = {plug: read_state_now(self.hass, plug) for plug in found.real_plugs}
        self.plug_lights = lights_among(self.hass, found.real_plugs)
        self.brightness = self._shown_brightness.look(self.plug_lights)
        to_follow = {*found.real_plugs, *found.looked_inside}
        if to_follow == self._followed:
            return
        if self._stop_following_plugs:
            self._stop_following_plugs()
        self._followed = to_follow
        self._stop_following_plugs = follow_state_changes(self.hass, list(to_follow), self._plug_changed)

    def find_power_sensors(self) -> None:
        """Its own, and those of the switches in it while they're in service (group_power.py).
        Looked up again when something in it may have changed."""
        if not self.uses_power:
            return
        sensors = power_sensors_to_read(self.hass, self.switch_id, self.power_sensors, self.assigned)
        if self._stop_following_power:
            if set(sensors) == set(self.sensor_watts):
                return
            self._stop_following_power()
        self.sensor_watts = {sensor: read_watts(read_state_now(self.hass, sensor)) for sensor in sensors}
        self._stop_following_power = follow_state_changes(self.hass, sensors, self._power_changed)
        self._power_total_changed()

    @callback
    def _power_changed(self, sensor: str, new_state: str | None) -> None:
        self.sensor_watts[sensor] = read_watts(new_state)
        self._power_total_changed()

    def _power_total_changed(self) -> None:
        self.watts = add_up_watts(list(self.sensor_watts.values()))
        self._update_running_and_energy()
        self.refresh_entities()

    def _update_running_and_energy(self) -> None:
        """Called when the power changes and when In service changes, so both stop and start
        at that very moment, even if the plug sends no new reading."""
        now = read_clock()
        watts = watts_to_count(self.watts, self.in_service)
        self.running_rule.new_reading(watts, now)
        self.energy.new_reading(watts, now)
        self.season_energy.new_reading(watts, now)
        self._recheck_running_later(now)

    def new_day(self, today: date) -> None:
        """At start-up, after a change to its settings, and every midnight, before the dates change In service (season_watch.py)."""
        starts = self.settings.get(IN_SERVICE_FROM)
        if not has_seasons(starts):
            return
        self.season_energy.new_day(today, starts, self.settings.get(IN_SERVICE_UNTIL), read_clock())
        self._update_running_and_energy()
        self.refresh_entities()

    def _recheck_running_later(self, now: float) -> None:
        """If power is up or down but not for long enough yet, look again once the delay has passed,
        so "running" turns on or off even if the plug sends no new reading."""
        self._stop_running_recheck()
        wait_seconds = self.running_rule.seconds_until_change(now)
        if wait_seconds is None:
            return

        @callback
        def recheck(_now: datetime) -> None:
            self._stop_waiting_to_recheck_running = None
            self.refresh_entities()

        self._stop_waiting_to_recheck_running = async_call_later(self.hass, wait_seconds, recheck)

    def _stop_running_recheck(self) -> None:
        if self._stop_waiting_to_recheck_running:
            self._stop_waiting_to_recheck_running()
            self._stop_waiting_to_recheck_running = None

    # ── Commands from the entities ────────────────────────────────────────
    async def turn_on(self, brightness: int | None = None, fade_seconds: float | None = None) -> None:
        """No brightness: each plug comes on at its own level."""
        await self._switch_plugs(True, brightness, fade_seconds)

    async def turn_off(self, fade_seconds: float | None = None) -> None:
        await self._switch_plugs(False, None, fade_seconds)

    async def _switch_plugs(self, turn_on: bool, brightness: int | None, fade_seconds: float | None) -> None:
        """Only online plugs are sent the command. When the switch is unavailable (out of service,
        or every plug offline) Home Assistant itself doesn't pass commands on, so none arrive here."""
        with first_time_round(self.switch_id, turn_on) as not_a_loop:
            if not_a_loop:
                self._remember_what_was_asked(brightness, fade_seconds)
                self._find_and_read_plugs()
                asked = {LightServiceArgument.BRIGHTNESS: brightness, LightServiceArgument.TRANSITION: fade_seconds}
                for_lights: dict[str, Any] = {key: value for key, value in asked.items() if value is not None}
                await send_plug_commands(self.hass, plugs_that_can_be_switched(self.plug_states), turn_on, for_lights)
                self.refresh_entities()  # asking for the level a plug is at already changes nothing there

    def _remember_what_was_asked(self, brightness: int | None, fade_seconds: float | None) -> None:
        self._stop_settling()
        if brightness is None:
            self._shown_brightness.forget()
            return

        @callback
        def settled(_now: datetime) -> None:
            """Look again even if no plug says anything: one may have stayed where it was."""
            self._stop_waiting_to_settle = None
            self._shown_brightness.settled()
            self._find_and_read_plugs()
            self.refresh_entities()

        wait_seconds = self._shown_brightness.ask(brightness, fade_seconds or 0)
        self._stop_waiting_to_settle = async_call_later(self.hass, wait_seconds, settled)

    def _stop_settling(self) -> None:
        if self._stop_waiting_to_settle:
            self._stop_waiting_to_settle()
            self._stop_waiting_to_settle = None

    @property
    def plugs_for_sharing(self) -> list[str]:
        """Every real plug this switch uses, to compare with other switches."""
        return plugs_for_sharing(self.hass, self.assigned)

    @property
    def switches_in_it(self) -> list[VirtualSwitch]:
        """Every virtual switch in this one, at any depth, in a Home Assistant group too."""
        inside = switches_inside(self.hass, self.assigned, only_in_service=False)
        running = running_switches(self.hass)
        return [running[each] for each in inside if each != self.switch_id and each in running]

    def set_in_service(self, in_service: bool) -> None:
        """The In service toggle. Everything in it goes along, except a switch whose plug another one
        has in service: that one stays out. Refuses to go in service while another switch has one of
        its own shared plugs in service, and says how to fix it."""
        if in_service:
            blocker = find_switch_holding_a_shared_plug(
                self.plugs_for_sharing, summaries_of_other_switches(self.hass, self.switch_id)
            )
            if blocker:
                plug, other = blocker
                raise ServiceValidationError(
                    translation_domain=DOMAIN,
                    translation_key=PLUG_IS_IN_SERVICE_ELSEWHERE,
                    translation_placeholders={
                        "plug": plug,
                        "other_switch": other.name,
                        "this_switch": self.name,
                    },
                )
        self._change_in_service(in_service)
        for inside in self.switches_in_it:
            if inside.in_service == in_service:
                continue
            if in_service:
                inside.start_in_service_if_free()
            else:
                inside._change_in_service(False)

    def set_automatic_schedule(self, on: bool) -> None:
        """The Automatic schedule toggle. Those of the switches in it go along. One without an
        Automatic schedule is left alone: nobody could see that it's off, or turn it back on."""
        for each in [self, *self.switches_in_it]:
            if each.settings[SCHEDULE_SWITCH]:
                each.restore_automatic_schedule(on)

    def restore_automatic_schedule(self, on: bool) -> None:
        """Only its own: after a restart, each comes back the way it was."""
        self.automatic_schedule_on = on
        self.refresh_entities()

    def _change_in_service(self, in_service: bool) -> None:
        self.in_service = in_service
        self._log_plugs_offline_or_back()
        offline_watch(self.hass).look_again()
        self._update_running_and_energy()
        # A group it's in counts its power only while it's in service.
        for other in running_switches(self.hass).values():
            other.find_power_sensors()
        self.refresh_entities()

    def put_in_service(self) -> None:
        """Take every switch sharing a plug with this one out of service, then put this one in.
        All in one go, with no waiting in between, so there is never a moment with two in service."""
        for other in switches_to_take_out_of_service(
            self.plugs_for_sharing, summaries_of_other_switches(self.hass, self.switch_id)
        ):
            other_switch = running_switch_of(self.hass, other.switch_id)
            if other_switch:
                other_switch.set_in_service(False)
        self.set_in_service(True)

    def start_in_service_if_free(self) -> None:
        """A brand-new switch, or one that goes along with its group: in service, unless a shared
        plug is already in service elsewhere."""
        self._change_in_service(
            should_start_in_service(
                self.plugs_for_sharing, summaries_of_other_switches(self.hass, self.switch_id)
            )
        )

    def restore_in_service(self, was_in_service: bool) -> None:
        """After a restart: come back the way we were, but never in service if a shared plug is
        already in service elsewhere (e.g. this switch was disabled while another took over).
        Only plugs assigned to both count here. A virtual switch may be in several groups. A plug shared through a group may come from someone
        editing the group: the page says so, and nobody is taken out of service without asking."""
        self._change_in_service(was_in_service and not self._assigned_plug_is_in_service_elsewhere())

    def _assigned_plug_is_in_service_elsewhere(self) -> bool:
        for other in other_switches(self.hass, self.switch_id):
            running = running_switch_of(self.hass, other.subentry_id)
            if running and running.in_service and set(running.plugs) & set(self.plugs):
                return True
        return False

    # ── Keeping the entities up to date ───────────────────────────────────
    def refresh_me_on_change(self, refresh: Callable[[], None]) -> Callable[[], None]:
        """An entity registers here to be told when anything changes. Returns an "unregister" function."""
        self._entities_to_refresh.append(refresh)
        return lambda: self._entities_to_refresh.remove(refresh)

    def refresh_entities(self) -> None:
        for refresh in list(self._entities_to_refresh):
            refresh()
