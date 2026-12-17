"""Digitales Register (Südtirol) for Home Assistant."""
from __future__ import annotations

import logging

from aiohttp import DummyCookieJar
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.aiohttp_client import async_create_clientsession
from homeassistant.helpers.typing import ConfigType

from .api import DigitalesRegisterApi
from .const import (
    CONF_BASE_URL,
    CONF_CHILD_NAME,
    CONF_STUDENT_ID,
    DOMAIN,
    LEGACY_CONF_HANDLE_MESSAGES,
    LEGACY_CONF_SWITCH_CHILD,
    OPTION_KEYS,
    PLATFORMS,
)
from .coordinator import DigitalesRegisterCoordinator
from .services import async_setup_services

_LOGGER = logging.getLogger(__name__)

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

type DigitalesRegisterConfigEntry = ConfigEntry[DigitalesRegisterCoordinator]


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register the services once, independent of the entries."""
    async_setup_services(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: DigitalesRegisterConfigEntry) -> bool:
    # Own session per entry without a shared cookie jar: api.py sends its own
    # session cookie, so several children/logins never mix.
    session = async_create_clientsession(hass, cookie_jar=DummyCookieJar())
    api = DigitalesRegisterApi(
        session,
        entry.data[CONF_BASE_URL],
        entry.data[CONF_USERNAME],
        entry.data[CONF_PASSWORD],
    )
    if not str(entry.options.get(CONF_STUDENT_ID) or "").strip():
        # Entries set up without a student ID (before 0.10.1): find it once.
        try:
            student_id = await api.async_get_student_id()
        except Exception as err:  # noqa: BLE001 - optional
            _LOGGER.debug("Schüler-ID nicht automatisch gefunden: %s", err)
            student_id = ""
        if student_id:
            _LOGGER.info("%s: Schüler-ID %s automatisch ermittelt", entry.title, student_id)
            hass.config_entries.async_update_entry(
                entry, options={**entry.options, CONF_STUDENT_ID: student_id}
            )
    coordinator = DigitalesRegisterCoordinator(hass, api, entry)
    await coordinator.async_config_entry_first_refresh()

    entry.runtime_data = coordinator
    entry.async_on_unload(entry.add_update_listener(_async_options_updated))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def _async_options_updated(hass: HomeAssistant, entry: DigitalesRegisterConfigEntry) -> None:
    """Options changed: keep the title in sync with the child's name and reload."""
    name = entry.options.get(CONF_CHILD_NAME)
    title = f"Digitales Register – {name}" if name else entry.title
    if title != entry.title:
        hass.config_entries.async_update_entry(entry, title=title)
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: DigitalesRegisterConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_migrate_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    if entry.version > 4:
        return False  # downgrade from a newer version

    data = dict(entry.data)
    if entry.version < 2:
        data.setdefault(CONF_CHILD_NAME, data.get(CONF_USERNAME, "Schüler"))
        data.setdefault("student_id", "")
    if entry.version < 4:
        # 0.10: settings move to entry.options; child switching and the
        # per-entry message switch are gone (one login per child).
        options = {**{k: data.pop(k) for k in OPTION_KEYS if k in data}, **entry.options}
        switch = data.pop(LEGACY_CONF_SWITCH_CHILD, False)
        data.pop(LEGACY_CONF_HANDLE_MESSAGES, None)
        if switch:
            _LOGGER.warning(
                "%s: Der Kindwechsel über ein gemeinsames Konto wird nicht mehr unterstützt. "
                "Bitte für jedes Kind den eigenen Eltern-Login als eigenen Eintrag anlegen.",
                entry.title,
            )
        hass.config_entries.async_update_entry(entry, data=data, options=options, version=4)
    return True
