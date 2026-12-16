"""HTTP client: login, retry on server errors, re-login on expired session."""
from unittest.mock import patch

import pytest
from aiohttp import ClientResponseError
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from custom_components.digitales_register.api import DigitalesRegisterApi, DigitalesRegisterAuthError

BASE = "https://meineschule.digitalesregister.it/v2"


@pytest.fixture(autouse=True)
def no_delay():
    with patch("custom_components.digitales_register.api.REQUEST_RETRY_DELAY_SECONDS", 0):
        yield


def _login(aioclient_mock, ok=True):
    aioclient_mock.post(
        f"{BASE}/api/auth/login",
        json={"loggedIn": ok} if ok else {"loggedIn": False, "error": "falsch"},
        cookies={"PHPSESSID": "abc"},
    )


async def test_retry_on_server_error(hass, aioclient_mock):
    _login(aioclient_mock)
    calls = {"n": 0}

    async def flaky(method, url, data):
        from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMockResponse

        calls["n"] += 1
        if calls["n"] == 1:
            return AiohttpClientMockResponse(method, url, status=502)
        return AiohttpClientMockResponse(method, url, json=[{"date": "2026-12-07", "items": []}])

    aioclient_mock.post(f"{BASE}/api/student/dashboard/dashboard", side_effect=flaky)
    api = DigitalesRegisterApi(async_get_clientsession(hass), BASE, "u", "p")
    result = await api.async_get_dashboard()
    assert result == [{"date": "2026-12-07", "items": []}]
    assert calls["n"] == 2


async def test_login_error(hass, aioclient_mock):
    _login(aioclient_mock, ok=False)
    api = DigitalesRegisterApi(async_get_clientsession(hass), BASE, "u", "p")
    with pytest.raises(DigitalesRegisterAuthError):
        await api.async_login()


async def test_client_error_is_not_retried(hass, aioclient_mock):
    _login(aioclient_mock)
    aioclient_mock.post(f"{BASE}/api/student/dashboard/absences", status=404)
    api = DigitalesRegisterApi(async_get_clientsession(hass), BASE, "u", "p")
    with pytest.raises(ClientResponseError):
        await api.async_get_absences()
    # 1x login + 1x absences, no retry for 4xx
    assert aioclient_mock.call_count == 2


async def test_get_student_id(hass, aioclient_mock):
    _login(aioclient_mock)
    aioclient_mock.get(f"{BASE}/student/subjects", text="<div class='x' ng-init='init(12345)'></div>")
    api = DigitalesRegisterApi(async_get_clientsession(hass), BASE, "u", "p")
    assert await api.async_get_student_id() == "12345"
