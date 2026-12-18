"""One running virtual switch: wires the plugs, the logic and the entities together.

WHAT THIS DOES
    Plugs change   -> plug_tracking tells us -> switch_state decides -> entities update.
    Switch pressed -> switch_state lists the online plugs -> plug_commands switches them.
    Power changes  -> power_monitoring decides "running" and adds up energy -> entities update.
    It holds the state every entity on the device shows, so they always agree.
READS
    The saved settings (one config entry), plug and power sensor states.
WRITES
    Plug service calls. Tells the device's entities to refresh.
"""

import time
from collections.abc import Callable

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.event import async_call_later

from .plug_commands import send_plug_commands
from .plug_tracking import follow_state_changes, read_state_now
from .power_monitoring import EnergyTotal, RunningRule, read_watts
from .settings_keys import (
    DEFAULT_SETTINGS,
    NAME,
    PLUGS,
    POWER_MONITORING,
    POWER_SENSOR,
    RUNNING_ABOVE_WATTS,
    RUNNING_FOR_SECONDS,
    SHOWS_ON_WHEN,
)
from .switch_state import SwitchState, plugs_that_can_be_switched, work_out_switch_state

def read_clock() -> float:
    """Seconds on a clock that never jumps (unlike the wall clock at daylight-saving changes)."""
    return time.monotonic()


class VirtualSwitch:
    """Everything one virtual switch knows while Home Assistant is running."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass = hass
        self.entry_id = entry.entry_id
        self.settings: dict = {**DEFAULT_SETTINGS, **entry.data, **entry.options}
        self.name: str = self.settings.get(NAME, entry.title)
        self.plugs: list[str] = list(self.settings.get(PLUGS, []))

        self.plug_states: dict[str, str | None] = {plug: None for plug in self.plugs}
        # Both start on; the entities that own them restore their last state at start-up.
        self.in_use_this_season = True
        self.automatic_schedule_on = True

        self.power_monitoring: bool = bool(self.settings.get(POWER_MONITORING))
        self.power_sensor: str | None = self.settings.get(POWER_SENSOR)
        self.watts: float | None = None
        self.running_rule = RunningRule(
            running_above_watts=float(self.settings[RUNNING_ABOVE_WATTS]),
            running_for_seconds=float(self.settings[RUNNING_FOR_SECONDS]),
        )
        self.energy = EnergyTotal()

        self._entities_to_refresh: list[Callable[[], None]] = []
        self._stop_waiting_to_recheck_running: Callable[[], None] | None = None

    # ── What the entities show ────────────────────────────────────────────
    @property
    def state(self) -> SwitchState:
        """On, off or unavailable, from the plugs. See switch_state.py."""
        return work_out_switch_state(
            self.plug_states, self.settings[SHOWS_ON_WHEN], self.in_use_this_season
        )

    @property
    def running(self) -> bool:
        """Running, by the rule in power_monitoring.py."""
        return self.running_rule.is_running(read_clock())

    # ── Start and stop ────────────────────────────────────────────────────
    def start(self) -> Callable[[], None]:
        """Read every plug and the power sensor now, then follow them. Returns a stop function."""
        for plug in self.plugs:
            self.plug_states[plug] = read_state_now(self.hass, plug)
        stop_following_plugs = follow_state_changes(self.hass, self.plugs, self._plug_changed)

        stop_following_power: Callable[[], None] | None = None
        if self.power_monitoring and self.power_sensor:
            self._power_changed(self.power_sensor, read_state_now(self.hass, self.power_sensor))
            stop_following_power = follow_state_changes(
                self.hass, [self.power_sensor], self._power_changed
            )

        def stop() -> None:
            stop_following_plugs()
            if stop_following_power:
                stop_following_power()
            self._stop_running_recheck()

        return stop

    # ── Listening to the plugs and the power sensor ───────────────────────
    @callback
    def _plug_changed(self, plug: str, new_state: str | None) -> None:
        self.plug_states[plug] = new_state
        self._refresh_entities()

    @callback
    def _power_changed(self, _sensor: str, new_state: str | None) -> None:
        now = read_clock()
        self.watts = read_watts(new_state)
        self.running_rule.new_reading(self.watts, now)
        self.energy.new_reading(self.watts, now)
        self._recheck_running_later(now)
        self._refresh_entities()

    def _recheck_running_later(self, now: float) -> None:
        """If power is up but not for long enough yet, look again once the delay has passed,
        so "running" turns on even if the plug sends no new reading."""
        self._stop_running_recheck()
        wait_seconds = self.running_rule.seconds_until_running(now)
        if wait_seconds is None:
            return

        @callback
        def recheck(_now) -> None:
            self._stop_waiting_to_recheck_running = None
            self._refresh_entities()

        self._stop_waiting_to_recheck_running = async_call_later(self.hass, wait_seconds, recheck)

    def _stop_running_recheck(self) -> None:
        if self._stop_waiting_to_recheck_running:
            self._stop_waiting_to_recheck_running()
            self._stop_waiting_to_recheck_running = None

    # ── Commands from the entities ────────────────────────────────────────
    async def turn_on(self) -> None:
        await self._switch_plugs(turn_on=True)

    async def turn_off(self) -> None:
        await self._switch_plugs(turn_on=False)

    async def _switch_plugs(self, turn_on: bool) -> None:
        """Only online plugs are sent the command. When the switch is unavailable (out of season,
        or every plug offline) Home Assistant itself doesn't pass commands on, so none arrive here."""
        await send_plug_commands(self.hass, plugs_that_can_be_switched(self.plug_states), turn_on)

    def set_in_use_this_season(self, in_use: bool) -> None:
        self.in_use_this_season = in_use
        self._refresh_entities()

    def set_automatic_schedule(self, on: bool) -> None:
        self.automatic_schedule_on = on
        self._refresh_entities()

    # ── Keeping the entities up to date ───────────────────────────────────
    def refresh_me_on_change(self, refresh: Callable[[], None]) -> Callable[[], None]:
        """An entity registers here to be told when anything changes. Returns an "unregister" function."""
        self._entities_to_refresh.append(refresh)
        return lambda: self._entities_to_refresh.remove(refresh)

    def _refresh_entities(self) -> None:
        for refresh in list(self._entities_to_refresh):
            refresh()
