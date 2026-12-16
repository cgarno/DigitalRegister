"""Data update coordinator: polls one Digitales Register login (one child)."""
from __future__ import annotations

import asyncio
import logging
from datetime import timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import DigitalesRegisterApi, DigitalesRegisterAuthError
from .const import (
    CONF_CHILD_NAME,
    CONF_NIGHT_END,
    CONF_NIGHT_INTERVAL,
    CONF_NIGHT_START,
    CONF_QUIET_WITHOUT_LESSONS,
    CONF_SCAN_INTERVAL,
    CONF_STUDENT_ID,
    DEFAULT_NIGHT_END,
    DEFAULT_NIGHT_INTERVAL,
    DEFAULT_NIGHT_START,
    DEFAULT_QUIET_WITHOUT_LESSONS,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    FAILURES_BEFORE_ISSUE,
    SUBJECT_DETAIL_MAX_AGE_MINUTES,
)
from .event_tracker import EventMixin
from .parsers import (
    _extract_calendar_lessons,
    _index_detail_entries,
    _notification_id,
    has_lessons_on,
    subject_has_detail,
    subject_row_id,
    subject_row_name,
    subject_rows,
    subject_signature,
)

_LOGGER = logging.getLogger(__name__)
SCHEDULE_DAYS = 5
# Max. simultaneous subject_detail requests (gentle on the school server).
SUBJECT_DETAIL_PARALLEL = 4


class DigitalesRegisterCoordinator(EventMixin, DataUpdateCoordinator[dict[str, Any]]):
    def __init__(
        self,
        hass: HomeAssistant,
        api: DigitalesRegisterApi,
        entry: ConfigEntry,
    ) -> None:
        self.api = api
        self.entry = entry
        super().__init__(
            hass,
            logger=_LOGGER,
            name=f"Digitales Register – {self.child_name}",
            config_entry=entry,
            update_interval=timedelta(minutes=int(self.option(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL))),
        )
        # subject_id -> {"signature", "fetched", "name", "detail"}
        self._subject_detail_cache: dict[str, dict[str, Any]] = {}
        self._detail_refresh_requested = False
        # Why the slow interval is active: "nacht", "kein_unterricht" or None.
        self.quiet_reason: str | None = None
        self._init_event_state(hass, entry)
        self._consecutive_failures = 0
        # getObservation responses, cached in memory (one request per observation).
        self._observation_cache: dict[str, dict[str, Any]] = {}

    # --- configuration -------------------------------------------------

    def option(self, key: str, default: Any = None) -> Any:
        """Read a setting from entry.options (0.10+) with entry.data as fallback."""
        if key in self.entry.options:
            return self.entry.options[key]
        return self.entry.data.get(key, default)

    @property
    def child_name(self) -> str:
        return str(self.option(CONF_CHILD_NAME) or self.entry.data.get("username") or "Schüler")

    @property
    def student_id(self) -> str:
        return str(self.option(CONF_STUDENT_ID, "") or "").strip()

    @property
    def device_info(self) -> DeviceInfo:
        identifier = self.entry.unique_id or self.entry.entry_id
        return DeviceInfo(
            identifiers={(DOMAIN, identifier)},
            name=f"Digitales Register – {self.child_name}",
            manufacturer="Digitales Register",
            model="Schüler-/Elternkonto",
            configuration_url=self.api.base_url,
        )

    # --- event fan-out ---------------------------------------------------

    async def _optional(self, key: str, awaitable, default):
        try:
            return await awaitable
        except Exception as err:  # optional modules must not break the whole integration
            _LOGGER.warning("Could not update Digitales Register %s: %s", key, err)
            return default

    async def _async_fetch_observation(self, observation_id: Any) -> dict[str, Any]:
        """Return the getObservation response (cached)."""
        if observation_id in (None, ""):
            return {}
        cache_key = str(observation_id)
        if cache_key in self._observation_cache:
            return self._observation_cache[cache_key]
        fetched = await self._optional(
            f"observation_{observation_id}",
            self.api.async_get_observation(observation_id),
            {},
        )
        if isinstance(fetched, dict) and isinstance(fetched.get("observation"), dict):
            # Some endpoints wrap the entity; unwrap but keep the outer fields.
            fetched = {**fetched, **fetched["observation"]}
        if not isinstance(fetched, dict):
            fetched = {}
        _LOGGER.debug("getObservation %s response: %s", observation_id, fetched)
        if fetched:
            self._observation_cache[cache_key] = fetched
        return fetched

    def request_detail_refresh(self) -> None:
        """Fetch all subject details on the next poll (e.g. refresh service)."""
        self._detail_refresh_requested = True

    async def _async_subject_details(
        self, subjects: dict[str, Any], notifications: list[dict[str, Any]]
    ) -> list[dict[str, Any]]:
        """Subject details for grades/observations, re-fetched only when needed.

        A subject is fetched again when its row in all_subjects changed, when a
        new grade/observation notification arrived, when the refresh service
        asked for it, or when the cached copy is older than
        SUBJECT_DETAIL_MAX_AGE_MINUTES. Everything else comes from the cache,
        which saves most requests of a poll.
        """
        if not self.student_id:
            return []

        now = dt_util.utcnow()
        max_age = timedelta(minutes=SUBJECT_DETAIL_MAX_AGE_MINUTES)
        new_entries_announced = any(
            isinstance(n, dict)
            and _notification_id(n)
            and _notification_id(n) not in self._known_notification_ids
            and str(n.get("type") or "").lower() in ("grade", "observation")
            for n in notifications
        )
        force = self._detail_refresh_requested or new_entries_announced
        self._detail_refresh_requested = False

        wanted: list[tuple[str, str, str]] = []  # (subject_id, name, signature)
        to_fetch: list[str] = []
        for row in subject_rows(subjects):
            subject_id = subject_row_id(row)
            if subject_id in (None, "") or not subject_has_detail(row):
                continue
            sid = str(subject_id)
            signature = subject_signature(row)
            wanted.append((sid, subject_row_name(row), signature))
            cached = self._subject_detail_cache.get(sid)
            if (
                force
                or cached is None
                or cached["signature"] != signature
                or now - cached["fetched"] > max_age
            ):
                to_fetch.append(sid)

        semaphore = asyncio.Semaphore(SUBJECT_DETAIL_PARALLEL)

        async def fetch(subject_id: str) -> Any:
            async with semaphore:
                return await self._optional(
                    f"subject_detail_{subject_id}",
                    self.api.async_get_subject_detail(self.student_id, _maybe_int(subject_id)),
                    None,
                )

        results = await asyncio.gather(*(fetch(sid) for sid in to_fetch))
        signatures = {sid: sig for sid, _, sig in wanted}
        for sid, detail in zip(to_fetch, results):
            if isinstance(detail, dict):
                self._subject_detail_cache[sid] = {
                    "signature": signatures[sid],
                    "fetched": now,
                    "detail": detail,
                }
        _LOGGER.debug(
            "Fachdetails: %s von %s neu abgefragt", len(to_fetch), len(wanted)
        )

        # Forget subjects that disappeared from the overview.
        wanted_ids = {sid for sid, _, _ in wanted}
        for sid in list(self._subject_detail_cache):
            if sid not in wanted_ids:
                del self._subject_detail_cache[sid]

        return [
            {"subject_id": _maybe_int(sid), "subject_name": name, "detail": self._subject_detail_cache[sid]["detail"]}
            for sid, name, _ in wanted
            if sid in self._subject_detail_cache
        ]

    async def _async_latest_observation_detail(
        self, subject_details: list[dict[str, Any]]
    ) -> dict[str, Any]:
        """Fetch getObservation for the newest observation (for the sensor)."""
        latest: dict[str, Any] | None = None
        for _, _, entry in _index_detail_entries(subject_details, "observations").values():
            if latest is None or str(entry.get("date") or "") > str(latest.get("date") or ""):
                latest = entry
        if not latest or latest.get("id") in (None, ""):
            return {}
        return await self._async_fetch_observation(latest["id"])

    def _apply_interval(self, calendar_lessons: list[dict[str, Any]] | None = None) -> None:
        """Poll less often at night and (optionally) on days without lessons."""
        day = int(self.option(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL))
        night = int(self.option(CONF_NIGHT_INTERVAL, DEFAULT_NIGHT_INTERVAL))
        start = int(self.option(CONF_NIGHT_START, DEFAULT_NIGHT_START))
        end = int(self.option(CONF_NIGHT_END, DEFAULT_NIGHT_END))
        now = dt_util.now()
        hour = now.hour
        is_night = start != end and (
            (start <= hour or hour < end) if start > end else (start <= hour < end)
        )
        quiet_day = False
        if calendar_lessons is not None and self.option(
            CONF_QUIET_WITHOUT_LESSONS, DEFAULT_QUIET_WITHOUT_LESSONS
        ):
            # Weekend, holidays: nothing changes at school, messages still arrive
            # (just less promptly).
            quiet_day = not has_lessons_on(calendar_lessons, now.date().isoformat())
        self.quiet_reason = "nacht" if is_night else ("kein_unterricht" if quiet_day else None)
        minutes = night if self.quiet_reason else day
        self.update_interval = timedelta(minutes=max(1, minutes))

    @property
    def _issue_id(self) -> str:
        return f"connection_failed_{self.entry.entry_id}"

    def _track_failure(self, err: Exception) -> None:
        self._consecutive_failures += 1
        if self._consecutive_failures == FAILURES_BEFORE_ISSUE:
            ir.async_create_issue(
                self.hass,
                DOMAIN,
                self._issue_id,
                is_fixable=False,
                severity=ir.IssueSeverity.WARNING,
                translation_key="connection_failed",
                translation_placeholders={
                    "child": self.child_name,
                    "count": str(self._consecutive_failures),
                    "error": str(err)[:200],
                },
            )

    def _track_success(self) -> None:
        if self._consecutive_failures >= FAILURES_BEFORE_ISSUE:
            ir.async_delete_issue(self.hass, DOMAIN, self._issue_id)
        self._consecutive_failures = 0

    async def _async_update_data(self) -> dict[str, Any]:
        await self.async_initialize_event_state()
        lessons_for_interval = None
        try:
            data = await self._async_fetch_all()
            lessons_for_interval = data.get("calendar_lessons")
        except ConfigEntryAuthFailed:
            raise
        except Exception as err:
            self._track_failure(err)
            raise
        finally:
            self._apply_interval(lessons_for_interval)
        self._track_success()
        return data

    async def _async_fetch_all(self) -> dict[str, Any]:
        try:
            today = dt_util.now().date()
            end_date = today + timedelta(days=SCHEDULE_DAYS - 1)

            dashboard = await self.api.async_get_dashboard()
            calendar_primary = await self.api.async_get_calendar(today)
            calendar_followup = await self.api.async_get_calendar(today + timedelta(days=SCHEDULE_DAYS))
            calendar_lessons = _extract_calendar_lessons([calendar_primary, calendar_followup])
            calendar_lessons = [
                lesson
                for lesson in calendar_lessons
                if lesson.get("date")
                and today.isoformat() <= str(lesson["date"]) <= end_date.isoformat()
            ]
        except DigitalesRegisterAuthError as err:
            # Starts Home Assistant's re-authentication flow (new password).
            raise ConfigEntryAuthFailed(f"Anmeldung fehlgeschlagen: {err}") from err
        except Exception as err:
            raise UpdateFailed(f"Fehler beim Abrufen der Kerndaten: {err}") from err

        absences = await self._optional("absences", self.api.async_get_absences(), {})
        lessons = await self._optional("lessons", self.api.async_get_lessons(), [])
        messages = await self._optional("messages", self.api.async_get_messages(), [])
        notifications = await self._optional("notifications", self.api.async_get_unread_notifications(), [])
        subjects: dict[str, Any] = {}
        subject_details: list[dict[str, Any]] = []
        if self.student_id:
            subjects = await self._optional("subjects", self.api.async_get_subjects(self.student_id), {})
            subject_details = await self._async_subject_details(subjects, notifications)

        await self._async_emit_events(messages, subject_details, notifications, dashboard)
        self._emit_schedule_changes(calendar_lessons, today.isoformat(), end_date.isoformat())
        await self._async_emit_exam_reminders(dashboard, today)
        await self._async_emit_absence_events(absences)
        latest_observation_detail = await self._async_latest_observation_detail(subject_details)

        return {
            "dashboard": dashboard,
            "calendar": calendar_primary,
            "calendar_followup": calendar_followup,
            "calendar_lessons": calendar_lessons,
            "schedule_start": today.isoformat(),
            "schedule_end": end_date.isoformat(),
            "absences": absences,
            "lessons": lessons,
            "messages": messages,
            "notifications": notifications,
            "subjects": subjects,
            "subject_details": subject_details,
            "observation_details": dict(self._observation_cache),
            "latest_observation_detail": latest_observation_detail,
        }


def _maybe_int(value: str) -> Any:
    try:
        return int(value)
    except (TypeError, ValueError):
        return value
