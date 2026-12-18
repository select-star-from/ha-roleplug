"""Shared test set-up: let Home Assistant's test harness load this custom integration."""

import pytest


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(request):
    """Every test that starts a Home Assistant may load custom_components/virtual_switches.
    The logic tests don't start one, so they skip this."""
    if "hass" in request.fixturenames:
        request.getfixturevalue("enable_custom_integrations")
    yield
