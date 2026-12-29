"""End-to-end tests for a virtual switch whose entity ids change while it's running, by hand or
from RolePlug's page. Nothing about the switch itself may change."""

import pytest
from homeassistant.const import STATE_OFF, STATE_ON
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry

from .fake_plugs import PLUG_A, TURN_OFF, add_fake_plugs
from .roleplug_setup import create_switch, roleplug_entry

PUMP = "Pump"
PUMP_IN_SERVICE = "switch.pump_in_service"
NEW_IN_SERVICE = "switch.fountain_in_service"


@pytest.mark.parametrize("in_service", [STATE_ON, STATE_OFF])
async def test_in_service_stays_as_it_is_under_a_new_entity_id(hass: HomeAssistant, in_service):
    await add_fake_plugs(hass, PLUG_A)
    await create_switch(hass, PUMP, [PLUG_A])
    if in_service == STATE_OFF:
        await hass.services.async_call("switch", TURN_OFF, {"entity_id": PUMP_IN_SERVICE}, blocking=True)
    entity_registry.async_get(hass).async_update_entity(PUMP_IN_SERVICE, new_entity_id=NEW_IN_SERVICE)
    await hass.async_block_till_done()
    assert hass.states.get(NEW_IN_SERVICE).state == in_service
    await hass.config_entries.async_reload(roleplug_entry(hass).entry_id)
    await hass.async_block_till_done()
    assert hass.states.get(NEW_IN_SERVICE).state == in_service
