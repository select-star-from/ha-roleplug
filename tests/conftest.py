"""Shared test set-up: a stand-in for Home Assistant's web pages.

RolePlug needs the frontend integration, for its page and its icon. The real one brings the whole
web interface, which these tests have no use for: this keeps only the list of scripts it loads.
"""

import pytest
from homeassistant.components import frontend
from pytest_homeassistant.common import mock_component


@pytest.fixture(autouse=True)
def stand_in_for_the_frontend(request):
    """The logic tests don't start a Home Assistant, so they skip this."""
    if "hass" in request.fixturenames:
        if "recorder_mock" in request.fixturenames:
            request.getfixturevalue("recorder_mock")  # has to be there before Home Assistant starts
        hass = request.getfixturevalue("hass")
        mock_component(hass, "frontend")
        hass.data[frontend.DATA_EXTRA_MODULE_URL] = frontend.UrlManager(lambda _change, _url: None, [])
