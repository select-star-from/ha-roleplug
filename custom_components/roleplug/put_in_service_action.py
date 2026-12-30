"""The "Put in service" action, for automations that change over on a date.

WHAT THIS DOES
    roleplug.put_in_service, given any entity of a virtual switch (the switch
    itself or its In service switch), puts that virtual switch in service. Any
    other switch sharing one of its plugs is taken out of service first, in the
    same step, so an automation doesn't have to get the order right.
    Example: on February 1, put Valentine's Lights in service; Christmas Lights,
    which shares the LEDs, steps aside automatically.
    Refused for a user who may not control that entity, as Home Assistant does for
    its own actions. Automations that start by themselves have no user, so they may.
READS
    The entity registry, to find which virtual switch the chosen entity belongs to.
    What the user who asked may control.
WRITES
    In service, on this switch and the ones it takes over from.
"""

import probatio as vol
from homeassistant.auth.permissions.const import POLICY_CONTROL
from homeassistant.const import ATTR_ENTITY_ID
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import (
    ServiceValidationError,
    Unauthorized,
    UnknownUser,
)
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import entity_registry

from .other_virtual_switches import running_switch_of
from .settings_keys import DOMAIN

PUT_IN_SERVICE = "put_in_service"
NOT_A_VIRTUAL_SWITCH = "not_a_virtual_switch"
"""Error name; its message is in strings.json under "exceptions"."""

PUT_IN_SERVICE_FIELDS = vol.Schema({vol.Required(ATTR_ENTITY_ID): cv.entity_ids})


async def refuse_who_may_not_control(call: ServiceCall) -> None:
    """Home Assistant checks this for actions on its own entities, but not for ones like this."""
    if call.context.user_id is None:
        return
    user = await call.hass.auth.async_get_user(call.context.user_id)
    if user is None:
        raise UnknownUser(context=call.context)
    for entity_id in call.data[ATTR_ENTITY_ID]:
        if not user.permissions.check_entity(entity_id, POLICY_CONTROL):
            raise Unauthorized(context=call.context, entity_id=entity_id, permission=POLICY_CONTROL)


def register_put_in_service_action(hass: HomeAssistant) -> None:
    """Make the action available. Done once, when the integration loads."""

    async def put_in_service(call: ServiceCall) -> None:
        await refuse_who_may_not_control(call)
        registry = entity_registry.async_get(hass)
        for entity_id in call.data[ATTR_ENTITY_ID]:
            registered = registry.async_get(entity_id)
            running = (
                running_switch_of(hass, registered.config_subentry_id)
                if registered and registered.platform == DOMAIN and registered.config_subentry_id
                else None
            )
            if running is None:
                raise ServiceValidationError(
                    translation_domain=DOMAIN,
                    translation_key=NOT_A_VIRTUAL_SWITCH,
                    translation_placeholders={"entity_id": entity_id},
                )
            running.put_in_service()

    hass.services.async_register(DOMAIN, PUT_IN_SERVICE, put_in_service, schema=PUT_IN_SERVICE_FIELDS)
