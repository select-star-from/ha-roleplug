"""Behaviour tests for plug_commands.py: which Home Assistant service each plug needs."""

from custom_components.virtual_switches.plug_commands import (
    TURN_OFF,
    TURN_ON,
    PlugCommand,
    plan_plug_commands,
)

SWITCH_PLUG = "switch.porch_plug"
OTHER_SWITCH_PLUG = "switch.garden_plug"
LIGHT_PLUG = "light.tree"


def test_light_plug_is_turned_on_with_light_turn_on():
    assert plan_plug_commands([LIGHT_PLUG], turn_on=True) == [PlugCommand("light", TURN_ON, [LIGHT_PLUG])]


def test_any_switch_or_light_can_be_a_plug():
    """Every entity id is sent to its own domain's service."""
    commands = plan_plug_commands([SWITCH_PLUG, LIGHT_PLUG, OTHER_SWITCH_PLUG], turn_on=False)
    assert commands == [
        PlugCommand("light", TURN_OFF, [LIGHT_PLUG]),
        PlugCommand("switch", TURN_OFF, [SWITCH_PLUG, OTHER_SWITCH_PLUG]),
    ]


def test_no_plugs_means_no_commands():
    assert plan_plug_commands([], turn_on=True) == []
