from __future__ import annotations

from datetime import datetime, timedelta

from homeassistant.components.calendar import CalendarEntity, CalendarEvent
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from .coordinator import DigitalesRegisterCoordinator
from .parsers import absence_groups


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator: DigitalesRegisterCoordinator = entry.runtime_data
    async_add_entities(
        [
            SchoolCalendar(coordinator, entry.entry_id),
            TasksCalendar(coordinator, entry.entry_id),
            ExamsCalendar(coordinator, entry.entry_id),
            AbsenceCalendar(coordinator, entry.entry_id),
        ]
    )


def _local_datetime(date_text: str, time_text: str) -> datetime:
    naive = datetime.fromisoformat(f"{date_text}T{time_text}:00")
    return naive.replace(tzinfo=dt_util.DEFAULT_TIME_ZONE)


class BaseRegisterCalendar(CoordinatorEntity[DigitalesRegisterCoordinator], CalendarEntity):
    _attr_has_entity_name = True
    _key = ""

    def __init__(self, coordinator, entry_id):
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry_id}_{self._key}"
        self._attr_translation_key = self._key
        self._attr_device_info = coordinator.device_info

    def _events(self) -> list[CalendarEvent]:
        raise NotImplementedError

    @property
    def event(self):
        now = dt_util.now()
        today = now.date()
        for event in self._events():
            if isinstance(event.start, datetime):
                if event.end >= now:
                    return event
            else:
                # All-day calendar events use date objects. Their end date is
                # exclusive, as required by Home Assistant's calendar model.
                if event.end > today:
                    return event
        return None

    async def async_get_events(self, hass, start_date, end_date):
        events = []
        start_day = start_date.date() if isinstance(start_date, datetime) else start_date
        end_day = end_date.date() if isinstance(end_date, datetime) else end_date

        for event in self._events():
            if isinstance(event.start, datetime):
                # Timed event: compare datetime with datetime.
                query_start = start_date
                query_end = end_date
                if not isinstance(query_start, datetime):
                    query_start = datetime.combine(query_start, datetime.min.time(), tzinfo=dt_util.DEFAULT_TIME_ZONE)
                if not isinstance(query_end, datetime):
                    query_end = datetime.combine(query_end, datetime.max.time(), tzinfo=dt_util.DEFAULT_TIME_ZONE)
                if event.end >= query_start and event.start <= query_end:
                    events.append(event)
            else:
                # All-day event: compare date with date. end is exclusive.
                if event.end > start_day and event.start <= end_day:
                    events.append(event)
        return events


class SchoolCalendar(BaseRegisterCalendar):
    _key = "school_calendar"
    _attr_icon = "mdi:calendar-school"

    def _events(self) -> list[CalendarEvent]:
        events: list[CalendarEvent] = []
        for lesson in self.coordinator.data.get("calendar_lessons", []):
            if not isinstance(lesson, dict):
                continue
            subject = (lesson.get("subject") or {}).get("name")
            if not subject or subject == "Pause":
                continue
            date_text = lesson.get("date")
            start_text = (lesson.get("timeStartObject") or {}).get("text")
            end_text = (lesson.get("timeEndObject") or {}).get("text")
            if not date_text or not start_text or not end_text:
                continue

            teachers = ", ".join(
                f"{t.get('firstName', '')} {t.get('lastName', '')}".strip()
                for t in lesson.get("teachers", [])
                if isinstance(t, dict)
            )
            rooms = ", ".join(
                str(room.get("name"))
                for room in lesson.get("rooms", [])
                if isinstance(room, dict) and room.get("name")
            )
            contents = [
                c.get("name")
                for c in lesson.get("lessonContents", [])
                if isinstance(c, dict) and c.get("name")
            ]

            description_parts: list[str] = []
            if teachers:
                description_parts.append(f"Lehrperson: {teachers}")
            if lesson.get("className"):
                description_parts.append(f"Klasse: {lesson['className']}")
            if rooms:
                description_parts.append(f"Raum: {rooms}")
            if lesson.get("isSubstitute"):
                description_parts.append("Vertretungsstunde")
            if contents:
                description_parts.append("Unterrichtsinhalt: " + " | ".join(contents))

            events.append(
                CalendarEvent(
                    summary=subject,
                    start=_local_datetime(date_text, start_text),
                    end=_local_datetime(date_text, end_text),
                    description="\n".join(description_parts) or None,
                )
            )
        events.sort(key=lambda e: e.start)
        return events


class TasksCalendar(BaseRegisterCalendar):
    """Homework and exams together (as before 0.10)."""

    _key = "tasks_calendar"
    _attr_icon = "mdi:clipboard-text-clock-outline"
    _only_exams = False

    def _events(self) -> list[CalendarEvent]:
        events: list[CalendarEvent] = []
        seen: set[str] = set()
        for day in self.coordinator.data.get("dashboard", []):
            if not isinstance(day, dict):
                continue
            date_text = day.get("date")
            if not date_text:
                continue
            for item in day.get("items", []):
                if not isinstance(item, dict):
                    continue
                # Dashboard also contains grades and other entries. Only
                # gradeGroup items belong in the Aufgaben/Prüfungen calendar.
                # Treating every non-homework entry as a Prüfung caused grades
                # to appear as bogus calendar events.
                item_type = str(item.get("type") or "")
                if item_type != "gradeGroup":
                    continue
                if self._only_exams and item.get("homework") in (1, True, "1"):
                    continue

                title = item.get("title") or "Aufgabe"
                key = f"{date_text}|{item.get('id')}|{title}"
                if key in seen:
                    continue
                seen.add(key)

                deadline = item.get("deadline")
                event_date = date_text
                if isinstance(deadline, str) and len(deadline) >= 10:
                    event_date = deadline[:10]

                start = datetime.fromisoformat(event_date).date()
                end = start + timedelta(days=1)
                kind = "Hausaufgabe" if item.get("homework") == 1 else (title or "Aufgabe/Prüfung")
                summary = f"{kind}: {item.get('subtitle')}" if item.get("subtitle") else kind

                description_parts = []
                if item.get("label"):
                    description_parts.append(f"Fach: {item['label']}")
                if item.get("deadlineFormatted"):
                    description_parts.append(f"Fällig: {item['deadlineFormatted']}")
                if item.get("subtitle"):
                    description_parts.append(item["subtitle"])

                events.append(
                    CalendarEvent(
                        summary=summary,
                        start=start,
                        end=end,
                        description="\n".join(description_parts) or None,
                    )
                )
        events.sort(key=lambda e: e.start)
        return events


class ExamsCalendar(TasksCalendar):
    """Only exams/tests, without homework."""

    _key = "exams_calendar"
    _attr_icon = "mdi:file-document-edit-outline"
    _only_exams = True


class AbsenceCalendar(BaseRegisterCalendar):
    """Recorded absences as all-day events."""

    _key = "absence_calendar"
    _attr_icon = "mdi:account-clock-outline"

    def _events(self) -> list[CalendarEvent]:
        events: list[CalendarEvent] = []
        for group in absence_groups(self.coordinator.data.get("absences")):
            try:
                day = datetime.fromisoformat(str(group.get("date"))[:10]).date()
            except (TypeError, ValueError):
                continue
            hours = ", ".join(str(h) for h in group["hours"])
            summary = f"Abwesend ({group['lessons']} Std.)" if group["lessons"] else "Abwesend"
            parts = [f"Status: {group['status']}"]
            if hours:
                parts.append(f"Stunden: {hours}")
            if group["minutes"]:
                parts.append(f"Minuten: {group['minutes']}")
            if group["note"]:
                parts.append(str(group["note"]))
            events.append(
                CalendarEvent(
                    summary=summary,
                    start=day,
                    end=day + timedelta(days=1),
                    description="\n".join(parts),
                )
            )
        events.sort(key=lambda e: e.start)
        return events
