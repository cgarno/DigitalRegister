from __future__ import annotations

import asyncio
import re
from datetime import date
from typing import Any

from aiohttp import ClientError, ClientResponse, ClientResponseError, ClientSession, ClientTimeout

from .const import REQUEST_RETRIES, REQUEST_RETRY_DELAY_SECONDS, REQUEST_TIMEOUT_SECONDS

_TIMEOUT = ClientTimeout(total=REQUEST_TIMEOUT_SECONDS)


_STUDENT_ID_RE = re.compile(r"""ng-init\s*=\s*["']\s*init\(\s*["']?(\d+)["']?\s*\)""")


def student_id_from_subjects_page(html: str) -> str:
    """Extract the student ID from the subjects page (``ng-init='init(12345)'``)."""
    match = _STUDENT_ID_RE.search(html or "")
    return match.group(1) if match else ""


class DigitalesRegisterError(Exception):
    """Base API error."""


class DigitalesRegisterAuthError(DigitalesRegisterError):
    """Authentication failed."""


class DigitalesRegisterApi:
    """Small client for the web API used by Digitales Register."""

    def __init__(self, session: ClientSession, base_url: str, username: str, password: str) -> None:
        self._session = session
        self._base_url = base_url.rstrip("/")
        self._username = username
        self._password = password
        self._logged_in = False
        self._cookies: dict[str, str] = {}
        # Parallel requests (e.g. subject details) must not log in several times.
        self._login_lock = asyncio.Lock()
        self._login_generation = 0

    @property
    def base_url(self) -> str:
        return self._base_url

    def _store_response_cookies(self, response: ClientResponse) -> None:
        for name, morsel in response.cookies.items():
            value = morsel.value
            max_age = morsel["max-age"]
            expires = morsel["expires"]
            if value.lower() == "deleted" or max_age == "0" or (expires and "1970" in expires):
                self._cookies.pop(name, None)
                continue
            self._cookies[name] = value

    def _request_headers(self) -> dict[str, str]:
        if not self._cookies:
            return {}
        return {"Cookie": "; ".join(f"{name}={value}" for name, value in self._cookies.items())}

    async def async_login(self) -> None:
        self._cookies.clear()
        async with self._session.post(
            f"{self._base_url}/api/auth/login",
            json={"username": self._username, "password": self._password},
            timeout=_TIMEOUT,
        ) as response:
            self._store_response_cookies(response)
            response.raise_for_status()
            data = await response.json(content_type=None)

        if not isinstance(data, dict) or not data.get("loggedIn"):
            error = data.get("error") if isinstance(data, dict) else None
            raise DigitalesRegisterAuthError(str(error or "Login fehlgeschlagen"))
        if not self._cookies:
            raise DigitalesRegisterAuthError("Login erfolgreich, aber kein Session-Cookie erhalten")
        self._logged_in = True
        self._login_generation += 1

    async def _async_relogin(self, generation: int) -> None:
        """Log in again unless another request already did since ``generation``."""
        async with self._login_lock:
            if self._logged_in and self._login_generation != generation:
                return
            self._logged_in = False
            await self.async_login()

    async def _request_once(
        self,
        method: str,
        path: str,
        payload: dict[str, Any] | None = None,
        as_text: bool = False,
    ) -> Any:
        """One request; transient failures (timeout, 5xx, dropped connection)
        are retried REQUEST_RETRIES times after a short pause."""
        attempt = 0
        while True:
            kwargs: dict[str, Any] = {"headers": self._request_headers(), "timeout": _TIMEOUT}
            if method == "POST":
                kwargs["json"] = payload or {}
            try:
                async with self._session.request(
                    method, f"{self._base_url}{path}", **kwargs
                ) as response:
                    self._store_response_cookies(response)
                    response.raise_for_status()
                    if as_text:
                        return await response.text()
                    return await response.json(content_type=None)
            except ClientResponseError as err:
                if err.status < 500 or attempt >= REQUEST_RETRIES:
                    raise
            except (TimeoutError, ClientError):
                if attempt >= REQUEST_RETRIES:
                    raise
            attempt += 1
            await asyncio.sleep(REQUEST_RETRY_DELAY_SECONDS)

    @staticmethod
    def _looks_logged_out(data: Any) -> bool:
        if isinstance(data, dict):
            return data.get("noSession") is True or data.get("forceLogout") is True
        if isinstance(data, str):
            value = data.lower()
            return "/v2/login" in value and "window.location" in value
        return False

    async def _request(
        self,
        method: str,
        path: str,
        payload: dict[str, Any] | None = None,
        as_text: bool = False,
    ) -> Any:
        if not self._logged_in:
            async with self._login_lock:
                if not self._logged_in:
                    await self.async_login()
        generation = self._login_generation
        try:
            data = await self._request_once(method, path, payload, as_text)
        except ClientResponseError as err:
            if err.status not in (401, 403):
                raise
            await self._async_relogin(generation)
            data = await self._request_once(method, path, payload, as_text)
        if self._looks_logged_out(data):
            await self._async_relogin(generation)
            data = await self._request_once(method, path, payload, as_text)
        return data

    async def _post(self, path: str, payload: dict[str, Any] | None = None) -> Any:
        return await self._request("POST", path, payload)

    async def _get(self, path: str) -> Any:
        return await self._request("GET", path)

    async def async_get_dashboard(self) -> list[dict[str, Any]]:
        data = await self._post("/api/student/dashboard/dashboard", {"viewFuture": True})
        return data if isinstance(data, list) else []

    async def async_get_calendar(self, start_date: date) -> dict[str, Any]:
        data = await self._post("/api/calendar/student", {"startDate": start_date.isoformat()})
        return data if isinstance(data, dict) else {}

    async def async_get_absences(self) -> dict[str, Any]:
        data = await self._post("/api/student/dashboard/absences")
        return data if isinstance(data, dict) else {}

    async def async_get_lessons(self) -> list[dict[str, Any]]:
        data = await self._get("/api/lesson/student")
        return data if isinstance(data, list) else []

    async def async_get_messages(self) -> list[dict[str, Any]]:
        data = await self._post("/api/message/getMyMessages")
        return data if isinstance(data, list) else []

    async def async_get_unread_notifications(self) -> list[dict[str, Any]]:
        data = await self._post("/api/notification/unread")
        return data if isinstance(data, list) else []

    async def async_get_subjects(self, student_id: str) -> dict[str, Any]:
        data = await self._post("/api/student/all_subjects", {"studentId": student_id})
        return data if isinstance(data, dict) else {}

    async def async_get_subject_detail(self, student_id: str, subject_id: int | str) -> dict[str, Any]:
        data = await self._post(
            "/api/student/subject_detail",
            {"studentId": student_id, "subjectId": subject_id},
        )
        return data if isinstance(data, dict) else {}

    async def async_get_observation(self, observation_id: int | str) -> dict[str, Any]:
        data = await self._post(
            "/api/student/entry/getObservation",
            {"observationId": observation_id},
        )
        return data if isinstance(data, dict) else {}

    async def async_get_grade(self, grade_id: int | str) -> dict[str, Any]:
        """Single grade incl. competences (observed: same shape as subject_detail grades)."""
        try:
            gid: int | str = int(str(grade_id))
        except ValueError:
            gid = grade_id
        data = await self._post("/api/student/entry/getGrade", {"gradeId": gid})
        return data if isinstance(data, dict) else {}

    async def async_mark_message_read(self, message_id: int | str) -> Any:
        return await self._post(
            "/api/message/markAsRead",
            {"messageId": message_id},
        )

    async def async_get_student_id(self) -> str:
        """Student ID of the logged-in child, or "" if not found.

        Observed 2026-12-11: the web app's subjects template
        ``/v2/student/subjects`` contains ``ng-init='init(12345)'``; the same ID
        is sent as ``studentId`` to /api/student/all_subjects.
        """
        html = await self._request("GET", "/student/subjects", as_text=True)
        return student_id_from_subjects_page(html if isinstance(html, str) else "")

    async def async_get_profile(self) -> dict[str, Any]:
        """Account profile (observed). Contains sensitive fields (2FA secret,
        tax code, e-mail): callers must only pick the harmless ones."""
        data = await self._post("/api/profile/get")
        if not isinstance(data, dict):
            return {}
        return {k: data.get(k) for k in ("roleName", "role", "name", "language")}

    async def async_extend_session(self, last_action: int) -> dict[str, Any]:
        data = await self._post("/api/auth/extendSession", {"lastAction": last_action})
        return data if isinstance(data, dict) else {}
