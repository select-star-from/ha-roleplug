"""End-to-end tests: a command for a whole area or device reaches the virtual switch, not its settings."""

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry, device_registry, entity_registry

from custom_components.roleplug.settings_keys import SCHEDULE_SWITCH

from .fake_plugs import TURN_OFF, add_fake_plugs
from .roleplug_setup import create_switch

PLUG = "switch.plug"
TREE, IN_SERVICE, SCHEDULE = "switch.tree", "switch.tree_in_service", "switch.tree_automatic_schedule"


@pytest.mark.parametrize("target", ["area_id", "device_id"])
async def test_turning_everything_off_does_not_put_a_switch_away_or_pause_it(hass: HomeAssistant, target: str):
    await add_fake_plugs(hass, PLUG)
    await create_switch(hass, "Tree", [PLUG], **{SCHEDULE_SWITCH: True})
    await hass.services.async_call("switch", "turn_on", {"entity_id": TREE}, blocking=True)
    await hass.async_block_till_done()
    assert hass.states.get(TREE).state == "on"
    device_id = entity_registry.async_get(hass).async_get(TREE).device_id
    area = area_registry.async_get(hass).async_create("Living room")
    device_registry.async_get(hass).async_update_device(device_id, area_id=area.id)

    ids = {"area_id": area.id, "device_id": device_id}
    await hass.services.async_call("switch", TURN_OFF, {}, target={target: ids[target]}, blocking=True)
    await hass.async_block_till_done()
    assert [hass.states.get(each).state for each in (TREE, IN_SERVICE, SCHEDULE)] == ["off", "on", "on"]
