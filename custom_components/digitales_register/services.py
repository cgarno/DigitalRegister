"""Services: mark_message_read, refresh."""
from __future__ import annotations

import voluptuous as vol
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant, ServiceCall, callback
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError

from .const import (
    ATTR_CONFIG_ENTRY_ID,
    DOMAIN,
    SERVICE_MARK_MESSAGE_READ,
    SERVICE_REFRESH,
)
from .coordinator import DigitalesRegisterCoordinator

# "entry_id" is the old field name (≤0.9); automations using it keep working.
_ENTRY_FIELDS = {
    vol.Optional(ATTR_CONFIG_ENTRY_ID): str,
    vol.Optional("entry_id"): str,
}

MARK_MESSAGE_READ_SCHEMA = vol.All(
    vol.Schema(
        {
            **_ENTRY_FIELDS,
            # Templates often render the ID as a string ("123"); the API expects an int.
            vol.Required("message_id"): vol.All(vol.Coerce(str), vol.Strip, vol.Coerce(int)),
        }
    ),
    vol.Any(
        vol.Schema({vol.Required(ATTR_CONFIG_ENTRY_ID): str}, extra=vol.ALLOW_EXTRA),
        vol.Schema({vol.Required("entry_id"): str}, extra=vol.ALLOW_EXTRA),
        msg="config_entry_id fehlt",
    ),
)

REFRESH_SCHEMA = vol.Schema(_ENTRY_FIELDS)


def _coordinator(hass: HomeAssistant, entry_id: str) -> DigitalesRegisterCoordinator:
    entry = hass.config_entries.async_get_entry(entry_id)
    if entry is None or entry.domain != DOMAIN:
        raise ServiceValidationError(f"Unbekannter Digitales-Register-Eintrag: {entry_id}")
    if entry.state is not ConfigEntryState.LOADED:
        raise ServiceValidationError(f"Eintrag {entry.title} ist nicht geladen")
    return entry.runtime_data


def _entry_id(call: ServiceCall) -> str | None:
    return call.data.get(ATTR_CONFIG_ENTRY_ID) or call.data.get("entry_id")


@callback
def async_setup_services(hass: HomeAssistant) -> None:
    async def mark_message_read(call: ServiceCall) -> None:
        coordinator = _coordinator(hass, _entry_id(call))
        message_id: int = call.data["message_id"]
        try:
            await coordinator.async_mark_message_read(message_id)
        except Exception as err:
            raise HomeAssistantError(
                f"Nachricht {message_id} konnte nicht als gelesen markiert werden: {err}"
            ) from err

    async def refresh(call: ServiceCall) -> None:
        entry_id = _entry_id(call)
        if entry_id:
            coordinators = [_coordinator(hass, entry_id)]
        else:
            coordinators = [
                e.runtime_data
                for e in hass.config_entries.async_entries(DOMAIN)
                if e.state is ConfigEntryState.LOADED
            ]
        for coordinator in coordinators:
            coordinator.request_detail_refresh()
            await coordinator.async_refresh()

    hass.services.async_register(
        DOMAIN, SERVICE_MARK_MESSAGE_READ, mark_message_read, schema=MARK_MESSAGE_READ_SCHEMA
    )
    hass.services.async_register(DOMAIN, SERVICE_REFRESH, refresh, schema=REFRESH_SCHEMA)
