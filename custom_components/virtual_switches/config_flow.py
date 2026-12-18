"""Entry point Home Assistant requires for the setup forms.

WHAT THIS DOES
    Nothing of its own. Home Assistant looks for a file with this name; importing
    the forms here is enough for it to find them.
    Add a virtual switch -> add_switch_form.py
    Edit setup           -> edit_setup_form.py
"""

from .add_switch_form import AddSwitchForm
from .edit_setup_form import EditSetupForm

__all__ = ["AddSwitchForm", "EditSetupForm"]
