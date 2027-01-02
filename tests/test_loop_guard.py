"""Behaviour tests for loop_guard.py: a command that comes back round to the same switch is stopped."""

from contextvars import copy_context

from custom_components.roleplug.loop_guard import first_time_round

CHRISTMAS = "christmas"
PORCH = "porch"
ON = True
OFF = False


def test_a_command_coming_back_round_is_stopped():
    with first_time_round(CHRISTMAS, ON) as first, first_time_round(PORCH, ON) as other, first_time_round(CHRISTMAS, ON) as again:
        assert (first, other, again) == (True, True, False)


def test_the_opposite_command_is_a_new_one():
    """An automation may answer "on" with "off"; that isn't the same command going round."""
    with first_time_round(CHRISTMAS, ON), first_time_round(CHRISTMAS, OFF) as opposite:
        assert opposite is True


def test_the_same_command_later_is_a_new_one():
    with first_time_round(CHRISTMAS, ON):
        pass
    with first_time_round(CHRISTMAS, ON) as later:
        assert later is True


def test_something_set_off_earlier_may_give_the_same_command_later():
    """An automation started by the command still knows about it, minutes after it was carried out."""
    with first_time_round(CHRISTMAS, ON):
        automation = copy_context()

    def give_the_command() -> bool:
        with first_time_round(CHRISTMAS, ON) as later:
            return later

    assert automation.run(give_the_command) is True
