"""Lets these tests use the real Powercalc: POWERCALC says which folder it was downloaded to.
Without that they're left out, so nobody needs Powercalc to work on RolePlug.
"""

import importlib
import os

import pytest

import custom_components

POWERCALC_FOLDER = os.environ.get("POWERCALC")

if POWERCALC_FOLDER:
    # Powercalc loads it, and the first time it logs that this computer has no fast way to shrink photos.
    importlib.import_module("homeassistant.components.camera")
    custom_components.__path__.append(os.path.join(POWERCALC_FOLDER, "custom_components"))
else:
    collect_ignore_glob = ["test_*.py"]


@pytest.fixture(autouse=True)
def use_custom_integrations(enable_custom_integrations):
    """Powercalc is one."""
