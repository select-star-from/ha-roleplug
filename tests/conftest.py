"""Shared test set-up: a stand-in for Home Assistant's web pages, and a check of the log.

RolePlug needs the frontend integration, for its page and its icon. The real one brings the whole
web interface, which these tests have no use for: this keeps only the list of scripts it loads.

An error in Home Assistant's log, or a warning about RolePlug, fails the test it happens in. A test
that causes one on purpose says so:  @pytest.mark.expect_in_log("part of the message")
"""

import logging
import traceback

import pytest
from homeassistant.components import frontend
from homeassistant.const import __version__ as HOME_ASSISTANT_VERSION
from pytest_homeassistant.common import mock_component

ROLEPLUG = "roleplug"
ROLEPLUG_FILES = "custom_components/roleplug/"
ALWAYS_THERE = "which has not been tested by Home Assistant"
"""Said about every custom integration."""
DEPRECATED = "deprecated"
IS_BETA = "b" in HOME_ASSISTANT_VERSION
"""Something newly deprecated in a beta often has no replacement yet in the Home Assistant people
have, so it can wait until the tests use that version."""
SLOW_TEST_COMPUTER = "asyncio"
"""Its warnings are about how long a step took. Its errors do count."""


class LogProblems(logging.Handler):
    def __init__(self) -> None:
        super().__init__(logging.WARNING)
        self.found = []

    def emit(self, record: logging.LogRecord) -> None:
        message = record.getMessage()
        where = "".join(traceback.format_exception(*record.exc_info)) if record.exc_info else ""
        if record.levelno < logging.ERROR:
            about_roleplug = ROLEPLUG in record.name or ROLEPLUG in message or ROLEPLUG_FILES in where
            can_wait = ALWAYS_THERE in message or (IS_BETA and DEPRECATED in message)
            if not about_roleplug or can_wait or record.name == SLOW_TEST_COMPUTER:
                return
        self.found.append(f"{record.levelname} {record.name}: {message}\n{where}")


@pytest.fixture(autouse=True)
def nothing_unexpected_in_the_log(request):
    problems = LogProblems()
    logging.getLogger().addHandler(problems)
    yield
    logging.getLogger().removeHandler(problems)
    expected = [text for mark in request.node.iter_markers("expect_in_log") for text in mark.args]
    unexpected = [each for each in problems.found if not any(text in each for text in expected)]
    assert not unexpected, "In Home Assistant's log, but not expected (see conftest.py):\n" + "\n".join(unexpected)
    missing = [text for text in expected if not any(text in each for each in problems.found)]
    assert not missing, f"Expected in Home Assistant's log, but not there: {missing}"


@pytest.fixture(autouse=True)
def stand_in_for_the_frontend(request):
    """The logic tests don't start a Home Assistant, so they skip this."""
    if "hass" in request.fixturenames:
        if "recorder_mock" in request.fixturenames:
            request.getfixturevalue("recorder_mock")  # has to be there before Home Assistant starts
        hass = request.getfixturevalue("hass")
        mock_component(hass, "frontend")
        hass.data[frontend.DATA_EXTRA_MODULE_URL] = frontend.UrlManager(lambda _change, _url: None, [])
