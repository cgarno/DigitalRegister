"""Config flow: one entry per Digitales Register login (= one child).

Parent accounts in the register are one login per child (observed via
/api/profile/get: "Eltern-Account 1 <Nachname> <Vorname>"). A second child is
added with "Eintrag hinzufügen" and its own login.
"""
from __future__ import annotations

import logging
from collections.abc import Mapping
from typing import Any

import voluptuous as vol
from aiohttp import DummyCookieJar
from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_create_clientsession
from homeassistant.helpers.selector import (
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .api import DigitalesRegisterApi, DigitalesRegisterAuthError
from .const import (
    CONF_BASE_URL,
    CONF_CHILD_NAME,
    CONF_EXAM_REMINDER_DAYS,
    CONF_NIGHT_END,
    CONF_NIGHT_INTERVAL,
    CONF_NIGHT_START,
    CONF_QUIET_WITHOUT_LESSONS,
    CONF_SCAN_INTERVAL,
    CONF_STUDENT_ID,
    DEFAULT_EXAM_REMINDER_DAYS,
    DEFAULT_NIGHT_END,
    DEFAULT_NIGHT_INTERVAL,
    DEFAULT_NIGHT_START,
    DEFAULT_QUIET_WITHOUT_LESSONS,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
)
from .parsers import child_name_from_profile, normalize_base_url

_LOGGER = logging.getLogger(__name__)

EXAMPLE_URL = "https://meineschule.digitalesregister.it/v2"



def account_key(base_url: str, username: str) -> str:
    """Unique id of an entry: school instance + login."""
    return f"{base_url.rstrip('/')}|{username}".lower()


def _valid_student_id(value: str) -> bool:
    return value == "" or value.isdigit()


def _number(minimum: int, maximum: int, unit: str | None = None) -> NumberSelector:
    config = NumberSelectorConfig(min=minimum, max=maximum, step=1, mode=NumberSelectorMode.BOX)
    if unit:
        config["unit_of_measurement"] = unit
    return NumberSelector(config)


def _password() -> TextSelector:
    return TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))


async def _async_test_login(hass, base_url: str, username: str, password: str) -> DigitalesRegisterApi:
    session = async_create_clientsession(hass, cookie_jar=DummyCookieJar())
    api = DigitalesRegisterApi(session, base_url, username, password)
    await api.async_login()
    await api.async_get_dashboard()
    return api


class DigitalesRegisterConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 4

    def __init__(self) -> None:
        self._account: dict[str, Any] = {}
        self._suggested_child_name = ""
        self._suggested_student_id = ""

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return DigitalesRegisterOptionsFlow()

    def _account_configured(self, base_url: str, username: str) -> bool:
        wanted = account_key(base_url, username)
        return any(
            account_key(e.data.get(CONF_BASE_URL, ""), e.data.get(CONF_USERNAME, "")) == wanted
            for e in self._async_current_entries(include_ignore=False)
        )

    async def _async_validate(
        self, user_input: dict[str, Any], errors: dict[str, str]
    ) -> DigitalesRegisterApi | None:
        """Normalize the URL and test the login. Fills ``errors`` on failure."""
        try:
            base_url = normalize_base_url(user_input[CONF_BASE_URL])
        except ValueError:
            errors[CONF_BASE_URL] = "invalid_url"
            return None
        user_input[CONF_BASE_URL] = base_url
        try:
            return await _async_test_login(
                self.hass, base_url, user_input[CONF_USERNAME].strip(), user_input[CONF_PASSWORD]
            )
        except DigitalesRegisterAuthError as err:
            _LOGGER.warning("Digitales Register authentication failed: %s", err)
            errors["base"] = "invalid_auth"
        except Exception as err:  # noqa: BLE001
            _LOGGER.warning("Digitales Register connection test failed (%s): %s", base_url, err)
            errors["base"] = "cannot_connect"
        return None

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            api = await self._async_validate(user_input, errors)
            if api is not None:
                base_url = user_input[CONF_BASE_URL]
                username = user_input[CONF_USERNAME].strip()
                await self.async_set_unique_id(account_key(base_url, username))
                self._abort_if_unique_id_configured()
                if self._account_configured(base_url, username):
                    return self.async_abort(reason="already_configured")
                self._account = {
                    CONF_BASE_URL: base_url,
                    CONF_USERNAME: username,
                    CONF_PASSWORD: user_input[CONF_PASSWORD],
                }
                try:
                    # Only harmless fields are read (see api.async_get_profile).
                    profile = await api.async_get_profile()
                    self._suggested_child_name = child_name_from_profile(profile)
                except Exception:  # noqa: BLE001 - optional
                    self._suggested_child_name = ""
                try:
                    self._suggested_student_id = await api.async_get_student_id()
                except Exception as err:  # noqa: BLE001 - optional
                    _LOGGER.debug("Schüler-ID nicht automatisch gefunden: %s", err)
                    self._suggested_student_id = ""
                return await self.async_step_child()

        previous = user_input or {}
        schema = vol.Schema(
            {
                vol.Required(CONF_BASE_URL, default=previous.get(CONF_BASE_URL, vol.UNDEFINED)): str,
                vol.Required(CONF_USERNAME, default=previous.get(CONF_USERNAME, vol.UNDEFINED)): str,
                vol.Required(CONF_PASSWORD): _password(),
            }
        )
        return self.async_show_form(
            step_id="user",
            data_schema=schema,
            errors=errors,
            description_placeholders={"example_url": EXAMPLE_URL},
        )

    async def async_step_child(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Name of the child (pre-filled from the profile) and optional student ID."""
        errors: dict[str, str] = {}
        if user_input is not None:
            name = user_input[CONF_CHILD_NAME].strip()
            student_id = str(user_input.get(CONF_STUDENT_ID) or "").strip()
            if not name:
                errors[CONF_CHILD_NAME] = "name_required"
            elif not _valid_student_id(student_id):
                errors[CONF_STUDENT_ID] = "invalid_student_id"
            else:
                return self.async_create_entry(
                    title=f"Digitales Register – {name}",
                    data=self._account,
                    options={
                        CONF_CHILD_NAME: name,
                        CONF_STUDENT_ID: student_id,
                        CONF_SCAN_INTERVAL: DEFAULT_SCAN_INTERVAL,
                        CONF_NIGHT_INTERVAL: DEFAULT_NIGHT_INTERVAL,
                        CONF_NIGHT_START: DEFAULT_NIGHT_START,
                        CONF_NIGHT_END: DEFAULT_NIGHT_END,
                        CONF_QUIET_WITHOUT_LESSONS: DEFAULT_QUIET_WITHOUT_LESSONS,
                        CONF_EXAM_REMINDER_DAYS: DEFAULT_EXAM_REMINDER_DAYS,
                    },
                )

        schema = vol.Schema(
            {
                vol.Required(CONF_CHILD_NAME, default=self._suggested_child_name or vol.UNDEFINED): str,
                vol.Optional(CONF_STUDENT_ID, default=self._suggested_student_id): str,
            }
        )
        return self.async_show_form(
            step_id="child",
            data_schema=schema,
            errors=errors,
            description_placeholders={"username": self._account.get(CONF_USERNAME, "")},
        )

    # --- re-authentication (new password) -------------------------------

    async def async_step_reauth(self, entry_data: Mapping[str, Any]) -> ConfigFlowResult:
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        entry = self._get_reauth_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            try:
                await _async_test_login(
                    self.hass, entry.data[CONF_BASE_URL], entry.data[CONF_USERNAME], user_input[CONF_PASSWORD]
                )
            except DigitalesRegisterAuthError:
                errors["base"] = "invalid_auth"
            except Exception:  # noqa: BLE001
                _LOGGER.exception("Digitales Register reauth failed")
                errors["base"] = "cannot_connect"
            else:
                return self.async_update_reload_and_abort(
                    entry, data_updates={CONF_PASSWORD: user_input[CONF_PASSWORD]}
                )

        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=vol.Schema({vol.Required(CONF_PASSWORD): _password()}),
            errors=errors,
            description_placeholders={
                "username": entry.data.get(CONF_USERNAME, ""),
                "child": entry.options.get(CONF_CHILD_NAME) or entry.data.get(CONF_CHILD_NAME, ""),
            },
        )

    # --- reconfigure (school URL, login) --------------------------------

    async def async_step_reconfigure(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            api = await self._async_validate(user_input, errors)
            if api is not None:
                username = user_input[CONF_USERNAME].strip()
                base_url = user_input[CONF_BASE_URL]
                new_key = account_key(base_url, username)
                old_key = account_key(entry.data[CONF_BASE_URL], entry.data[CONF_USERNAME])
                if new_key != old_key and self._account_configured(base_url, username):
                    return self.async_abort(reason="already_configured")
                # The unique id stays: the device is identified by it, so a new
                # one would orphan the device and its entities.
                return self.async_update_reload_and_abort(
                    entry,
                    data_updates={
                        CONF_BASE_URL: base_url,
                        CONF_USERNAME: username,
                        CONF_PASSWORD: user_input[CONF_PASSWORD],
                    },
                )

        schema = vol.Schema(
            {
                vol.Required(CONF_BASE_URL, default=entry.data[CONF_BASE_URL]): str,
                vol.Required(CONF_USERNAME, default=entry.data.get(CONF_USERNAME, "")): str,
                vol.Required(CONF_PASSWORD): _password(),
            }
        )
        return self.async_show_form(step_id="reconfigure", data_schema=schema, errors=errors)


class DigitalesRegisterOptionsFlow(OptionsFlow):
    """Name, student ID, polling and reminders. Stored in entry.options."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        entry = self.config_entry
        errors: dict[str, str] = {}

        def current(key: str, default: Any) -> Any:
            return entry.options.get(key, entry.data.get(key, default))

        if user_input is not None:
            user_input[CONF_CHILD_NAME] = user_input[CONF_CHILD_NAME].strip()
            user_input[CONF_STUDENT_ID] = str(user_input.get(CONF_STUDENT_ID) or "").strip()
            for key in (
                CONF_SCAN_INTERVAL,
                CONF_NIGHT_INTERVAL,
                CONF_NIGHT_START,
                CONF_NIGHT_END,
                CONF_EXAM_REMINDER_DAYS,
            ):
                user_input[key] = int(user_input[key])
            if not user_input[CONF_CHILD_NAME]:
                errors[CONF_CHILD_NAME] = "name_required"
            elif not _valid_student_id(user_input[CONF_STUDENT_ID]):
                errors[CONF_STUDENT_ID] = "invalid_student_id"
            else:
                # The update listener in __init__.py renames the entry and reloads it.
                return self.async_create_entry(data={**entry.options, **user_input})

        schema = vol.Schema(
            {
                vol.Required(CONF_CHILD_NAME, default=current(CONF_CHILD_NAME, "")): str,
                vol.Optional(CONF_STUDENT_ID, default=str(current(CONF_STUDENT_ID, "") or "")): str,
                vol.Required(
                    CONF_SCAN_INTERVAL, default=int(current(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL))
                ): _number(5, 240, "min"),
                vol.Required(
                    CONF_NIGHT_INTERVAL, default=int(current(CONF_NIGHT_INTERVAL, DEFAULT_NIGHT_INTERVAL))
                ): _number(5, 720, "min"),
                vol.Required(
                    CONF_NIGHT_START, default=int(current(CONF_NIGHT_START, DEFAULT_NIGHT_START))
                ): _number(0, 23, "h"),
                vol.Required(
                    CONF_NIGHT_END, default=int(current(CONF_NIGHT_END, DEFAULT_NIGHT_END))
                ): _number(0, 23, "h"),
                vol.Required(
                    CONF_QUIET_WITHOUT_LESSONS,
                    default=bool(current(CONF_QUIET_WITHOUT_LESSONS, DEFAULT_QUIET_WITHOUT_LESSONS)),
                ): bool,
                vol.Required(
                    CONF_EXAM_REMINDER_DAYS,
                    default=int(current(CONF_EXAM_REMINDER_DAYS, DEFAULT_EXAM_REMINDER_DAYS)),
                ): _number(-1, 14),
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema, errors=errors)
