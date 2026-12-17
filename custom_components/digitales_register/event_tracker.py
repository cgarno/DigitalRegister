"""Turning polled data into Home Assistant events.

``EventMixin`` is mixed into the coordinator. It remembers (persisted in
.storage) which grades, observations, homework, messages, absences and exam
reminders were already announced, so every item fires exactly once.
"""
from __future__ import annotations

import logging
from collections.abc import Callable
from datetime import date
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers.storage import Store

from .const import (
    CONF_EXAM_REMINDER_DAYS,
    DEFAULT_EXAM_REMINDER_DAYS,
    EVENT_ABSENCE,
    EVENT_EXAM_REMINDER,
    EVENT_GRADE,
    EVENT_HOMEWORK,
    EVENT_MESSAGE,
    EVENT_OBSERVATION,
    EVENT_SCHEDULE_CHANGE,
)
from .parsers import (
    COMPETENCE_MAX_POINTS,
    _competences,
    _dashboard_exams,
    _dashboard_homeworks,
    _find_rating,
    _grade_event_from_notification,
    _grade_key,
    _homework_event_data,
    _homework_key,
    _index_detail_entries,
    _lesson_slot,
    _lesson_snapshot,
    _message_event_data,
    _message_id,
    _message_is_unread,
    _notification_id,
    _numeric,
    _observation_event,
    _observation_key,
    _points_summary,
    _schedule_changes,
    absence_groups,
)

_LOGGER = logging.getLogger(__name__)
STORAGE_VERSION = 1

EventListener = Callable[[str, dict[str, Any]], None]


class EventMixin:
    """Event bookkeeping for DigitalesRegisterCoordinator."""

    hass: HomeAssistant
    entry: ConfigEntry
    def _init_event_state(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        """Called from the coordinator's __init__."""
        self._event_listeners: list[EventListener] = []
        self._store = Store(
            hass,
            STORAGE_VERSION,
            f"digitales_register.{entry.entry_id}",
        )
        self._state_loaded = False
        self._baseline_initialized = False
        self._notification_baseline_initialized = False
        self._homework_baseline_initialized = False
        self._message_baseline_initialized = False
        self._known_grade_keys: set[str] = set()
        self._known_observation_keys: set[str] = set()
        self._known_notification_ids: set[str] = set()
        self._known_homework_keys: set[str] = set()
        # Messages for which an event was already fired (persisted). Prevents the
        # same message from being forwarded again on every poll.
        self._fired_message_ids: set[str] = set()
        # Messages acknowledged via mark_message_read. Treated as read locally even
        # if the register still reports them as unread for a while.
        self._read_message_ids: set[str] = set()
        self._exam_reminders_sent: set[str] = set()
        self._known_absence_keys: set[str] = set()
        self._absence_baseline_initialized = False
        self._lesson_snapshot: dict[str, dict[str, Any]] | None = None
        self._lesson_window_end: str = ""

    @callback
    def async_add_event_listener(self, listener: EventListener) -> CALLBACK_TYPE:
        """Event entities subscribe here; returns an unsubscribe callback."""
        self._event_listeners.append(listener)

        @callback
        def remove() -> None:
            if listener in self._event_listeners:
                self._event_listeners.remove(listener)

        return remove

    @callback
    def _fire(self, event_type: str, data: dict[str, Any]) -> None:
        """Fire the HA bus event (automations) and update the event entities."""
        self.hass.bus.async_fire(event_type, data)
        for listener in list(self._event_listeners):
            try:
                listener(event_type, data)
            except Exception:  # noqa: BLE001 - an entity must never break polling
                _LOGGER.exception("Event-Entität konnte %s nicht verarbeiten", event_type)

    async def async_initialize_event_state(self) -> None:
        """Load IDs already emitted for grades/observations/messages."""
        if self._state_loaded:
            return
        stored = await self._store.async_load() or {}
        self._baseline_initialized = bool(stored.get("baseline_initialized", False))
        self._notification_baseline_initialized = bool(stored.get("notification_baseline_initialized", False))
        self._homework_baseline_initialized = bool(stored.get("homework_baseline_initialized", False))
        self._message_baseline_initialized = bool(stored.get("message_baseline_initialized", False))
        self._known_grade_keys = {str(v) for v in stored.get("grades", [])}
        self._known_observation_keys = {str(v) for v in stored.get("observations", [])}
        self._known_notification_ids = {str(v) for v in stored.get("notifications", [])}
        self._known_homework_keys = {str(v) for v in stored.get("homeworks", [])}
        self._fired_message_ids = {str(v) for v in stored.get("fired_messages", [])}
        self._read_message_ids = {str(v) for v in stored.get("read_messages", [])}
        self._exam_reminders_sent = {str(v) for v in stored.get("exam_reminders", [])}
        self._known_absence_keys = {str(v) for v in stored.get("absences", [])}
        self._absence_baseline_initialized = bool(stored.get("absence_baseline_initialized", False))
        self._state_loaded = True

    async def _async_save_event_state(self) -> None:
        await self._store.async_save(
            {
                "baseline_initialized": self._baseline_initialized,
                "notification_baseline_initialized": self._notification_baseline_initialized,
                "homework_baseline_initialized": self._homework_baseline_initialized,
                "message_baseline_initialized": self._message_baseline_initialized,
                "grades": sorted(self._known_grade_keys),
                "observations": sorted(self._known_observation_keys),
                "notifications": sorted(self._known_notification_ids),
                "homeworks": sorted(self._known_homework_keys),
                "fired_messages": sorted(self._fired_message_ids),
                "read_messages": sorted(self._read_message_ids),
                "exam_reminders": sorted(self._exam_reminders_sent),
                "absences": sorted(self._known_absence_keys),
                "absence_baseline_initialized": self._absence_baseline_initialized,
            }
        )

    def message_is_unread(self, message: dict[str, Any]) -> bool:
        """Unread according to the API and not acknowledged via the service."""
        if _message_id(message) in self._read_message_ids:
            return False
        return _message_is_unread(message)

    async def async_mark_message_read(self, message_id: int) -> None:
        """Mark a message as read in the register and remember it locally."""
        result = await self.api.async_mark_message_read(message_id)
        # Observed response: {"success": true, "timeReadTimeStamp": "..."}
        if isinstance(result, dict) and result.get("success") is False:
            raise RuntimeError(f"Register meldet success=false: {result}")
        self._read_message_ids.add(str(message_id))
        self._fired_message_ids.add(str(message_id))
        await self._async_save_event_state()
        # Update sensors right away with the local read state; the next regular
        # poll fetches the register's state. No immediate re-poll: that used to
        # re-fire the message event when the register was slow to update.
        if self.data is not None:
            self.async_update_listeners()

    async def _async_emit_message_events(self, messages: list[dict[str, Any]]) -> None:
        """Fire digitales_register_message exactly once per message ID."""
        unread: list[dict[str, Any]] = []
        for message in messages:
            if not isinstance(message, dict):
                continue
            if not message.get("label_incoming", True):
                continue
            if not _message_id(message) or not self.message_is_unread(message):
                continue
            unread.append(message)

        changed = False
        if not self._message_baseline_initialized:
            # Up to 0.5.x unread messages were fired on every poll, so they have
            # already been forwarded. Take them as baseline instead of resending.
            self._fired_message_ids.update(_message_id(m) for m in unread)
            self._message_baseline_initialized = True
            changed = True
        else:
            for message in unread:
                message_id = _message_id(message)
                if message_id in self._fired_message_ids:
                    continue
                self._fire(
                    EVENT_MESSAGE,
                    _message_event_data(message, self.entry.entry_id, self.child_name),
                )
                self._fired_message_ids.add(message_id)
                changed = True

        # Keep the stored sets small: forget IDs the register no longer returns.
        # Only prune on a non-empty response so a failed request wipes nothing.
        current_ids = {_message_id(m) for m in messages if isinstance(m, dict) and _message_id(m)}
        if current_ids:
            for known in (self._fired_message_ids, self._read_message_ids):
                stale = known - current_ids
                if stale:
                    known.difference_update(stale)
                    changed = True

        if changed:
            await self._async_save_event_state()

    async def _async_emit_events(
        self,
        messages: list[dict[str, Any]],
        subject_details: list[dict[str, Any]],
        notifications: list[dict[str, Any]],
        dashboard: list[dict[str, Any]],
    ) -> None:
        """Fire HA events for actionable incoming data."""
        await self._async_emit_message_events(messages)

        grade_index = _index_detail_entries(subject_details, "grades")
        observation_index = _index_detail_entries(subject_details, "observations")

        current_grade_keys: set[str] = set()
        current_observation_keys: set[str] = set()
        grades_to_emit: list[dict[str, Any]] = []
        observations_to_emit: list[dict[str, Any]] = []
        homeworks_to_emit: list[dict[str, Any]] = []

        current_homework_keys: set[str] = set()
        for homework in _dashboard_homeworks(dashboard):
            key = _homework_key(homework)
            if not key:
                continue
            current_homework_keys.add(key)
            if self._homework_baseline_initialized and key not in self._known_homework_keys:
                homeworks_to_emit.append(
                    {
                        **_homework_event_data(
                            homework, self.entry.entry_id, self.child_name, self.student_id
                        ),
                        "_keys": [key],
                    }
                )

        if not self._homework_baseline_initialized:
            # Dashboard contains future homework as well. Treat everything visible on
            # install/upgrade as existing state and only emit items that appear later.
            self._known_homework_keys.update(current_homework_keys)
            self._homework_baseline_initialized = True
            await self._async_save_event_state()

        notification_ids = {
            _notification_id(n) for n in notifications
            if isinstance(n, dict) and _notification_id(n)
        }

        if not self._notification_baseline_initialized:
            # Existing unread notifications may be old. Establish a separate baseline
            # on upgrade/install instead of flooding Home Assistant once.
            self._known_notification_ids.update(notification_ids)
            self._notification_baseline_initialized = True
            await self._async_save_event_state()
        else:
            for notification in notifications:
                if not isinstance(notification, dict):
                    continue
                notification_id = _notification_id(notification)
                if not notification_id or notification_id in self._known_notification_ids:
                    continue
                if notification.get("deleted") or notification.get("isFuture") or notification.get("unpublished"):
                    self._known_notification_ids.add(notification_id)
                    continue
                if notification.get("action") not in (None, "created"):
                    self._known_notification_ids.add(notification_id)
                    continue

                notification_type = str(notification.get("type") or "").lower()
                object_id = str(notification.get("objectId") or "")
                if notification_type == "grade" and f"id:{object_id}" in self._known_grade_keys:
                    self._known_notification_ids.add(notification_id)
                    continue
                if notification_type == "observation" and f"id:{object_id}" in self._known_observation_keys:
                    self._known_notification_ids.add(notification_id)
                    continue
                if notification_type == "grade":
                    match = grade_index.get(object_id)
                    if not match and object_id:
                        # subject_detail may lag behind the notification: fetch the
                        # single grade (incl. competence points) directly.
                        fetched_grade = await self._optional(
                            f"grade_{object_id}", self.api.async_get_grade(object_id), {}
                        )
                        if isinstance(fetched_grade, dict) and fetched_grade.get("id") not in (None, ""):
                            match = (fetched_grade.get("subjectId"), None, fetched_grade)
                    keys = [f"id:{object_id}"] if object_id else []
                    if match:
                        keys.append(_grade_key(match[0], match[2]))
                    grades_to_emit.append(
                        {
                            **_grade_event_from_notification(
                                notification,
                                dashboard,
                                self.entry.entry_id,
                                self.child_name,
                                self.student_id,
                                match,
                            ),
                            "_notification_id": notification_id,
                            "_keys": keys,
                        }
                    )
                elif notification_type == "observation":
                    match = observation_index.get(object_id)
                    subject_id, subject_name, detail_entry = match or (None, None, {})
                    fetched = await self._async_fetch_observation(object_id)
                    keys = [f"id:{object_id}"] if object_id else []
                    if match:
                        keys.append(_observation_key(subject_id, detail_entry))
                    observations_to_emit.append(
                        {
                            **_observation_event(
                                entry_id=self.entry.entry_id,
                                child_name=self.child_name,
                                student_id=self.student_id,
                                subject_id=subject_id,
                                subject=subject_name,
                                observation_id=notification.get("objectId"),
                                notification=notification,
                                detail_entry=detail_entry,
                                fetched=fetched,
                            ),
                            "_notification_id": notification_id,
                            "_keys": keys,
                        }
                    )
                # Other notification types are not persisted so they can be
                # implemented later without being hidden.

        emitted_grade_ids = {
            str(e.get("grade_id")) for e in grades_to_emit if e.get("grade_id") not in (None, "")
        }
        emitted_observation_ids = {
            str(e.get("observation_id"))
            for e in observations_to_emit
            if e.get("observation_id") not in (None, "")
        }

        for subject_data in subject_details:
            subject_id = subject_data.get("subject_id")
            subject_name = subject_data.get("subject_name")
            detail = subject_data.get("detail") or {}

            for grade in detail.get("grades", []) if isinstance(detail.get("grades"), list) else []:
                if not isinstance(grade, dict):
                    continue
                key = _grade_key(subject_id, grade)
                grade_id = str(grade.get("id") or "")
                current_grade_keys.add(key)
                if grade_id and (grade_id in emitted_grade_ids or f"id:{grade_id}" in self._known_grade_keys):
                    continue
                if key in self._known_grade_keys:
                    continue
                value, _ = _find_rating(grade)
                competences = _competences(grade)
                points, points_text = _points_summary(competences)
                grades_to_emit.append(
                    {
                        "entry_id": self.entry.entry_id,
                        "child_name": self.child_name,
                        "student_id": self.student_id,
                        "subject_id": subject_id,
                        "subject": subject_name,
                        "grade_id": grade.get("id"),
                        "date": grade.get("date") or grade.get("createdAt"),
                        "value": value if value is not None else (points_text or grade.get("name")),
                        "actual_value": value,
                        "rating_numeric": _numeric(value),
                        "topic": grade.get("name"),
                        "type": grade.get("typeName") or grade.get("type"),
                        "weight": grade.get("weight"),
                        "competences": competences,
                        "points": points,
                        "points_text": points_text,
                        "max_points": COMPETENCE_MAX_POINTS if points is not None else None,
                        "note": grade.get("note") or grade.get("description") or grade.get("comment"),
                        "created": grade.get("created"),
                        "raw": grade,
                        "_keys": [key] + ([f"id:{grade_id}"] if grade_id else []),
                    }
                )

            observations = detail.get("observations", [])
            for observation in observations if isinstance(observations, list) else []:
                if not isinstance(observation, dict):
                    continue
                key = _observation_key(subject_id, observation)
                observation_id = str(observation.get("id") or "")
                current_observation_keys.add(key)
                if observation_id and (
                    observation_id in emitted_observation_ids
                    or f"id:{observation_id}" in self._known_observation_keys
                ):
                    continue
                if key in self._known_observation_keys:
                    continue
                if not self._baseline_initialized:
                    continue  # baseline run: no requests for historical entries

                fetched = await self._async_fetch_observation(observation.get("id"))
                observations_to_emit.append(
                    {
                        **_observation_event(
                            entry_id=self.entry.entry_id,
                            child_name=self.child_name,
                            student_id=self.student_id,
                            subject_id=subject_id,
                            subject=subject_name,
                            observation_id=observation.get("id"),
                            notification=None,
                            detail_entry=observation,
                            fetched=fetched,
                        ),
                        "_keys": [key] + ([f"id:{observation_id}"] if observation_id else []),
                    }
                )

        # If no state exists yet, use the first refresh as the baseline. This avoids
        # flooding HA with historical grades/observations after installation/update.
        if not self._baseline_initialized:
            self._known_grade_keys.update(current_grade_keys)
            self._known_observation_keys.update(current_observation_keys)
            self._baseline_initialized = True
            await self._async_save_event_state()
            return

        changed = False
        for event_type, events, known in (
            (EVENT_GRADE, grades_to_emit, self._known_grade_keys),
            (EVENT_OBSERVATION, observations_to_emit, self._known_observation_keys),
            (EVENT_HOMEWORK, homeworks_to_emit, self._known_homework_keys),
        ):
            for event_data in events:
                keys = event_data.pop("_keys", None) or []
                notification_id = event_data.pop("_notification_id", None)
                self._fire(event_type, event_data)
                known.update(k for k in keys if k)
                if notification_id:
                    self._known_notification_ids.add(str(notification_id))
                changed = True

        if changed:
            await self._async_save_event_state()

    def _emit_schedule_changes(self, lessons: list[dict[str, Any]], first: str, last: str) -> None:
        """Fire an event per changed lesson (substitution, cancellation, ...)."""
        current: dict[str, dict[str, Any]] = {}
        for lesson in lessons:
            snap = _lesson_snapshot(lesson)
            if snap["subject"] == "Pause":
                continue
            current[_lesson_slot(lesson)] = snap
        previous = self._lesson_snapshot
        previous_end = self._lesson_window_end
        self._lesson_snapshot = current
        self._lesson_window_end = last
        if previous is None or not current:
            return  # first poll after start (or failed calendar): baseline only
        # Days that newly enter the window are not "changes".
        for change in _schedule_changes(previous, current, first, min(last, previous_end)):
            after = change["after"] or {}
            before = change["before"] or {}
            self._fire(
                EVENT_SCHEDULE_CHANGE,
                {
                    "entry_id": self.entry.entry_id,
                    "child_name": self.child_name,
                    "student_id": self.student_id,
                    "change": change["change"],
                    "date": change["date"],
                    "hour": after.get("hour") or before.get("hour"),
                    "start": after.get("start") or before.get("start"),
                    "end": after.get("end") or before.get("end"),
                    "subject": after.get("subject") or before.get("subject"),
                    "subject_before": before.get("subject"),
                    "teachers": after.get("teachers") or [],
                    "teachers_before": before.get("teachers") or [],
                    "substitute": after.get("substitute", False),
                    "before": change["before"],
                    "after": change["after"],
                },
            )

    async def _async_emit_exam_reminders(self, dashboard: list[dict[str, Any]], today) -> None:
        """Fire digitales_register_exam_reminder once per exam, N days ahead."""
        days_ahead = int(self.option(CONF_EXAM_REMINDER_DAYS, DEFAULT_EXAM_REMINDER_DAYS))
        if days_ahead < 0:
            return
        changed = False
        present: set[str] = set()
        for exam in _dashboard_exams(dashboard):
            key = _homework_key(exam)
            present.add(key)
            when = str(exam.get("deadline") or exam.get("date") or "")[:10]
            try:
                exam_day = date.fromisoformat(when)
            except ValueError:
                continue
            days_until = (exam_day - today).days
            if days_until < 0 or days_until > days_ahead or key in self._exam_reminders_sent:
                continue
            self._fire(
                EVENT_EXAM_REMINDER,
                {
                    "entry_id": self.entry.entry_id,
                    "child_name": self.child_name,
                    "student_id": self.student_id,
                    "exam_id": exam.get("id"),
                    "subject": exam.get("label"),
                    "title": exam.get("title"),
                    "description": exam.get("subtitle") or "",
                    "date": when,
                    "deadline": exam.get("deadline"),
                    "deadline_formatted": exam.get("deadlineFormatted"),
                    "days_until": days_until,
                    "raw": exam,
                },
            )
            self._exam_reminders_sent.add(key)
            changed = True
        stale = self._exam_reminders_sent - present
        if stale and dashboard:
            self._exam_reminders_sent -= stale
            changed = True
        if changed:
            await self._async_save_event_state()

    async def _async_emit_absence_events(self, absences: Any) -> None:
        """Fire digitales_register_absence for newly entered absences."""
        if not isinstance(absences, dict) or "absences" not in absences:
            return  # request failed: do not touch the stored state
        groups = absence_groups(absences)
        keys = {g["key"] for g in groups}
        if not self._absence_baseline_initialized:
            self._known_absence_keys = keys
            self._absence_baseline_initialized = True
            await self._async_save_event_state()
            return
        changed = False
        for group in groups:
            if group["key"] in self._known_absence_keys:
                continue
            self._fire(
                EVENT_ABSENCE,
                {
                    "entry_id": self.entry.entry_id,
                    "child_name": self.child_name,
                    "student_id": self.student_id,
                    **{k: v for k, v in group.items() if k != "key"},
                },
            )
            changed = True
        if keys != self._known_absence_keys:
            self._known_absence_keys = keys
            changed = True
        if changed:
            await self._async_save_event_state()

