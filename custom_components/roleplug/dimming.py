"""How bright the virtual light is, and whether it can dim.  (pure: no Home Assistant imports)

WHAT THIS DOES
    can_dim: from the color modes a light says it has.
    average_brightness: how bright the plugs really are.
    ShownBrightness: what the virtual light shows. That's the brightness asked for, so a slider
        stays where it was put while plugs fade, answer one by one or round the number. Once a
        plug is dimmed on its own, that's no longer true, so it shows what the plugs really are.
READS
    What each plug that's a light says about itself. Whoever uses it keeps the time.
WRITES
    Nothing outside this file.
"""

from collections.abc import Iterable
from dataclasses import dataclass

CANNOT_DIM = {"onoff", "unknown"}
"""Every other color mode has a brightness, color included."""
ROUNDING = 3
"""Out of 255. Many dimmers count to 99 or 100, so what they report can be off by a little over 1%."""
SETTLING_SECONDS = 5.0
"""How long plugs get to reach the brightness asked for, on top of any fade."""


@dataclass(frozen=True)
class PlugLight:
    """One plug that's a light."""

    is_on: bool
    can_dim: bool
    can_fade: bool
    brightness: int | None
    """1 to 255, or None while it's off or doesn't say."""


def can_dim(color_modes: Iterable[str]) -> bool:
    return any(mode not in CANNOT_DIM for mode in color_modes)


def levels(lights: Iterable[PlugLight]) -> list[int]:
    """Of those that are on and can dim: one that can't dim says nothing about how bright it should be."""
    return [light.brightness for light in lights if light.is_on and light.can_dim and light.brightness is not None]


def average_brightness(lights: Iterable[PlugLight]) -> int | None:
    found = levels(lights)
    return round(sum(found) / len(found)) if found else None


class ShownBrightness:
    def __init__(self) -> None:
        self._asked_for: int | None = None
        self._settling = False

    def ask(self, brightness: int, fade_seconds: float) -> float:
        """Returns how many seconds to wait before calling settled()."""
        self._asked_for = brightness
        self._settling = True
        return fade_seconds + SETTLING_SECONDS

    def settled(self) -> None:
        """The plugs have had their time. From now on, one at another level was dimmed on its own."""
        self._settling = False

    def forget(self) -> None:
        """Turned off, or on without saying how bright: it's up to the plugs."""
        self._asked_for = None

    def look(self, lights: Iterable[PlugLight]) -> int | None:
        """What to show now."""
        lights = list(lights)
        if self._asked_for is not None and not self._settling:
            found = levels(lights)
            if not found or any(abs(level - self._asked_for) > ROUNDING for level in found):
                self.forget()
        return average_brightness(lights) if self._asked_for is None else self._asked_for
