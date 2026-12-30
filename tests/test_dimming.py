"""Behaviour tests for dimming.py: whether the virtual light can dim, and how bright it shows."""

import pytest

from custom_components.roleplug.dimming import (
    SETTLING_SECONDS,
    PlugLight,
    ShownBrightness,
    can_dim,
)

FORTY_PERCENT = 102
EIGHTY_PERCENT = 204
FULL = 255
FADE_SECONDS = 30


def dimmer(brightness: int | None) -> PlugLight:
    """None: it's off."""
    return PlugLight(is_on=brightness is not None, can_dim=True, can_fade=True, brightness=brightness)


ON_OFF_ONLY = PlugLight(is_on=True, can_dim=False, can_fade=False, brightness=None)


def asked_for(brightness: int) -> ShownBrightness:
    """The plugs have had their time."""
    shown = ShownBrightness()
    shown.ask(brightness, fade_seconds=0)
    shown.settled()
    return shown


@pytest.mark.parametrize(
    ("modes", "answer"),
    [(["brightness"], True), (["color_temp", "xy"], True), (["onoff"], False), (["unknown"], False), ([], False)],
)
def test_a_light_can_dim_unless_it_only_turns_on_and_off(modes: list[str], answer: bool):
    assert can_dim(modes) is answer


def test_with_nothing_asked_for_it_shows_the_average_of_the_dimmers_that_are_on():
    lights = [dimmer(FORTY_PERCENT), dimmer(EIGHTY_PERCENT), dimmer(None), ON_OFF_ONLY]
    assert ShownBrightness().look(lights) == (FORTY_PERCENT + EIGHTY_PERCENT) / 2


def test_with_no_dimmer_on_there_is_no_brightness():
    assert ShownBrightness().look([dimmer(None), ON_OFF_ONLY]) is None


def test_it_shows_what_was_asked_for_while_the_plugs_get_there():
    shown = ShownBrightness()
    assert shown.ask(FORTY_PERCENT, FADE_SECONDS) == FADE_SECONDS + SETTLING_SECONDS
    assert shown.look([dimmer(FULL), dimmer(None)]) == FORTY_PERCENT


def test_a_plug_that_rounds_the_number_does_not_move_it():
    assert asked_for(FORTY_PERCENT).look([dimmer(FORTY_PERCENT - 2), dimmer(FORTY_PERCENT + 1)]) == FORTY_PERCENT


def test_a_plug_dimmed_on_its_own_shows_what_the_plugs_really_are():
    shown = asked_for(FORTY_PERCENT)
    lights = [dimmer(FORTY_PERCENT), dimmer(EIGHTY_PERCENT)]
    assert shown.look(lights) == (FORTY_PERCENT + EIGHTY_PERCENT) / 2
    # It stays over, even if the plug happens to come back near the old number.
    assert shown.look([dimmer(FORTY_PERCENT + 2)]) == FORTY_PERCENT + 2


def test_once_every_dimmer_is_off_what_was_asked_for_is_over():
    shown = asked_for(FORTY_PERCENT)
    assert shown.look([dimmer(None), ON_OFF_ONLY]) is None


def test_turning_on_without_a_brightness_leaves_it_to_the_plugs():
    shown = asked_for(FORTY_PERCENT)
    shown.forget()
    assert shown.look([dimmer(FULL)]) == FULL
