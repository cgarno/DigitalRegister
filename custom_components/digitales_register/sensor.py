from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from .coordinator import DigitalesRegisterCoordinator
from .parsers import (
    _competences,
    _find_rating,
    _numeric,
    _points_summary,
    _quill_to_text,
    absence_groups,
    subject_row_id,
    subject_row_name,
)

# Keep the identifiers stable for the reconstructed sensors. Do not delete
# existing entities in Home Assistant's entity registry when upgrading.
DEFINITIONS = [
    ("messages_unread", "Nachrichten ungelesen", "mdi:email-alert-outline"),
    ("messages_total", "Nachrichten gesamt", "mdi:email-multiple-outline"),
    ("notifications_unread", "Benachrichtigungen ungelesen", "mdi:bell-outline"),
    ("absences", "Abwesenheiten", "mdi:account-clock-outline"),
    ("schedule", "Stundenplan", "mdi:calendar-clock"),
    ("last_message", "Letzte Mitteilung", "mdi:email-outline"),
    ("last_grade", "Letzte Bewertung", "mdi:star-circle-outline"),
    ("last_observation", "Letzte Beobachtung", "mdi:comment-text-outline"),
    ("grades_total", "Bewertungen gesamt", "mdi:counter"),
    ("semester_average", "Semesterdurchschnitt", "mdi:chart-line"),
    ("year_average", "Jahresdurchschnitt", "mdi:chart-timeline-variant"),
    ("absences_unexcused", "Unentschuldigte Absenzen", "mdi:alert-circle-outline"),
    ("late_arrivals", "Verspätungen", "mdi:clock-alert-outline"),
    ("next_homework", "Nächste Hausaufgabe", "mdi:notebook-edit-outline"),
    ("next_exam", "Nächste Prüfung", "mdi:file-document-edit-outline"),
    ("next_lesson", "Nächster Unterricht", "mdi:book-clock-outline"),
    ("lessons_today", "Unterricht heute", "mdi:school-outline"),
    ("lesson_contents_today", "Unterrichtsinhalte heute", "mdi:text-box-outline"),
    ("schedule_next_5_days", "Stundenplan nächste 5 Tage", "mdi:calendar-week"),
    ("absence_percentage", "Abwesenheit Prozent", "mdi:percent-outline"),
    ("last_entry", "Letzter Eintrag", "mdi:clipboard-text-clock-outline"),
    ("next_homework_date", "Nächste Hausaufgabe am", "mdi:calendar-check-outline"),
    ("next_exam_date", "Nächste Prüfung am", "mdi:calendar-alert"),
]

UNITS = {"absence_percentage": "%"}

# Numeric sensors get a state class so HA keeps long-term statistics.
NUMERIC = {
    "messages_unread",
    "messages_total",
    "notifications_unread",
    "absences",
    "schedule",
    "grades_total",
    "semester_average",
    "year_average",
    "absences_unexcused",
    "late_arrivals",
    "lessons_today",
    "lesson_contents_today",
    "schedule_next_5_days",
    "absence_percentage",
}
DATES = {"next_homework_date", "next_exam_date"}


def _dicts(value):
    return [v for v in value if isinstance(v, dict)] if isinstance(value, list) else []


def _date(value):
    if not value:
        return None
    try:
        return date.fromisoformat(str(value)[:10])
    except (TypeError, ValueError):
        return None


def _lessons(data):
    return _dicts(data.get("calendar_lessons"))


def _lesson_time(lesson, key):
    obj = lesson.get(key) or {}
    if isinstance(obj, dict):
        return str(obj.get("text") or "")[:5]
    return ""


def _lesson_row(lesson):
    subject = lesson.get("subject") or {}
    if not isinstance(subject, dict):
        subject = {}
    teachers = [" ".join(str(t.get(k) or "") for k in ("firstName", "lastName")).strip() for t in _dicts(lesson.get("teachers"))]
    contents = [str(c.get("name")) for c in _dicts(lesson.get("lessonContents")) if c.get("name")]
    return {
        "beginn": _lesson_time(lesson, "timeStartObject"),
        "ende": _lesson_time(lesson, "timeEndObject"),
        "fach": subject.get("name") or "Unterricht",
        "lehrpersonen": [t for t in teachers if t],
        "klasse": lesson.get("className") or "",
        "vertretung": bool(lesson.get("isSubstitute")),
        "inhalt": " | ".join(contents),
    }


def _days(data):
    grouped = defaultdict(list)
    for lesson in _lessons(data):
        day = str(lesson.get("date") or "")[:10]
        subject = lesson.get("subject") or {}
        if not day or (isinstance(subject, dict) and subject.get("name") == "Pause"):
            continue
        grouped[day].append(_lesson_row(lesson))
    for rows in grouped.values():
        rows.sort(key=lambda r: r["beginn"] or "99:99")
    return dict(sorted(grouped.items()))


def _dashboard_items(data):
    items = []
    for day in _dicts(data.get("dashboard")):
        for item in _dicts(day.get("items")):
            row = dict(item)
            row.setdefault("date", day.get("date"))
            items.append(row)
    return items


def _task(item):
    return str(item.get("type") or "") == "gradeGroup"


def _homework(item):
    return item.get("homework") in (1, True, "1") or str(item.get("type") or "").lower() == "homework"


def _task_rows(data, homework):
    today = dt_util.now().date()
    rows = [r for r in _dashboard_items(data) if _task(r) and _homework(r) == homework]
    rows = [r for r in rows if (_date(r.get("deadline") or r.get("date")) or date.min) >= today]
    rows.sort(key=lambda r: str(r.get("deadline") or r.get("date") or ""))
    return rows


def _message_rows(data):
    return [m for m in _dicts(data.get("messages")) if m.get("label_incoming", True)]


def _subject_rows(data):
    subjects = data.get("subjects") or {}
    return _dicts(subjects.get("subjects")) if isinstance(subjects, dict) else []


def _grade_rows(data):
    grades = []
    for item in _dicts(data.get("subject_details")):
        detail = item.get("detail") or {}
        for grade in _dicts(detail.get("grades")):
            grades.append({**grade, "fach": item.get("subject_name")})
    for subject in _subject_rows(data):
        name = (subject.get("subject") or {}).get("name") if isinstance(subject.get("subject"), dict) else None
        for grade in _dicts(subject.get("grades")):
            grades.append({**grade, "fach": name})
    unique = {}
    for grade in grades:
        key = str(grade.get("id") or (grade.get("fach"), grade.get("date"), grade.get("grade")))
        unique[key] = grade
    return list(unique.values())


def _observation_rows(data):
    """Observations from subject_detail, enriched with getObservation data."""
    cache = data.get("observation_details") or {}
    result = []
    for item in _dicts(data.get("subject_details")):
        detail = item.get("detail") or {}
        for observation in _dicts(detail.get("observations")):
            fetched = cache.get(str(observation.get("id"))) if isinstance(cache, dict) else None
            row = {**observation, **(fetched if isinstance(fetched, dict) else {})}
            row["fach"] = item.get("subject_name")
            rating, field = _find_rating(fetched, observation)
            row["_rating"] = rating
            row["_rating_field"] = field
            result.append(row)
    return result


def _observation_state(row):
    name = str(row.get("typeName") or "Beobachtung")
    rating = row.get("_rating")
    if rating not in (None, ""):
        return f"{name}: {rating}"[:255]
    return name[:255]


def _absence_stats(data):
    absences = data.get("absences")
    if not isinstance(absences, dict):
        return None
    stats = absences.get("statistics")
    return stats if isinstance(stats, dict) else {}


def _grade_title(row):
    return str(row.get("name") or row.get("typeName") or row.get("type") or "Bewertung")


def _grade_state(row):
    value, _ = _find_rating(row)
    _, points_text = _points_summary(_competences(row))
    shown = value if value not in (None, "") else points_text
    title = _grade_title(row)
    return (f"{title}: {shown}" if shown not in (None, "") else title)[:255]


def _entry_rows(data):
    """Grades and observations together, like the register's subject page."""
    rows = [{**g, "_kind": "bewertung"} for g in _grade_rows(data) if not g.get("cancelled")]
    rows += [{**o, "_kind": "beobachtung"} for o in _observation_rows(data) if not o.get("cancelled")]
    return rows


def _last(rows, keys):
    if not rows:
        return None
    return max(rows, key=lambda r: str(next((r.get(k) for k in keys if r.get(k)), "")))


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    coordinator: DigitalesRegisterCoordinator = entry.runtime_data
    async_add_entities([RegisterSensor(coordinator, entry.entry_id, *definition) for definition in DEFINITIONS])

    # One average sensor per subject (disabled by default). Subjects can appear
    # later in the school year, so new ones are added after each update.
    known: set[str] = set()

    @callback
    def add_subject_sensors() -> None:
        new = []
        for row in _subject_rows(coordinator.data or {}):
            subject_id = subject_row_id(row)
            if subject_id in (None, "") or str(subject_id) in known:
                continue
            known.add(str(subject_id))
            new.append(SubjectAverageSensor(coordinator, entry.entry_id, str(subject_id), subject_row_name(row)))
        if new:
            async_add_entities(new)

    add_subject_sensors()
    entry.async_on_unload(coordinator.async_add_listener(add_subject_sensors))


class RegisterSensor(CoordinatorEntity[DigitalesRegisterCoordinator], SensorEntity):
    _attr_has_entity_name = True

    def __init__(self, coordinator, entry_id, key, name, icon):
        # ``name`` is only documentation; the shown name comes from translations.
        super().__init__(coordinator)
        self._key = key
        self._attr_translation_key = key
        self._attr_unique_id = f"{entry_id}_{key}"
        self._attr_icon = icon
        self._attr_native_unit_of_measurement = UNITS.get(key)
        self._attr_device_info = coordinator.device_info
        if key in NUMERIC:
            self._attr_state_class = SensorStateClass.MEASUREMENT
        if key in DATES:
            self._attr_device_class = SensorDeviceClass.DATE

    @property
    def native_value(self):
        data = self.coordinator.data or {}
        key = self._key
        messages = _message_rows(data)
        if key == "messages_unread":
            return sum(self.coordinator.message_is_unread(m) for m in messages)
        if key == "messages_total":
            return len(messages)
        if key == "notifications_unread":
            return len(_dicts(data.get("notifications")))
        if key == "schedule":
            return len(_lessons(data))
        if key in ("absences", "absences_unexcused", "late_arrivals", "absence_percentage"):
            stats = _absence_stats(data)
            if stats is None:
                return None
            if key == "absences":
                counter = stats.get("counter")
                return counter if counter is not None else sum(g["lessons"] for g in absence_groups(data.get("absences")))
            if key == "absences_unexcused":
                return stats.get("notJustified")
            if key == "late_arrivals":
                return stats.get("delayed")
            return _numeric(stats.get("percentage"))
        if key == "last_entry":
            r = _last(_entry_rows(data), ("date", "createdTimeStamp", "created"))
            if not r:
                return None
            return _grade_state(r) if r["_kind"] == "bewertung" else _observation_state(r)
        if key == "last_message":
            m = _last(messages, ("timeSent", "date"))
            return (m.get("subject") or "Mitteilung")[:255] if m else None
        if key == "grades_total":
            return len(_grade_rows(data)) if self.coordinator.student_id else None
        if key in ("semester_average", "year_average"):
            subjects = data.get("subjects") or {}
            field = "averageSemester" if key == "semester_average" else "averageYear"
            return _numeric(subjects.get(field)) if isinstance(subjects, dict) else None
        if key in DATES:
            rows = _task_rows(data, key == "next_homework_date")
            return _date(rows[0].get("deadline") or rows[0].get("date")) if rows else None
        if key == "last_grade":
            r = _last(_grade_rows(data), ("date", "createdAt"))
            if not r:
                return None
            return _grade_state(r)
        if key == "last_observation":
            r = _last(_observation_rows(data), ("date", "created"))
            return _observation_state(r) if r else None
        if key in ("next_homework", "next_exam"):
            rows = _task_rows(data, key == "next_homework")
            return str(rows[0].get("subtitle") or rows[0].get("title") or "Aufgabe")[:255] if rows else None
        if key == "next_lesson":
            now = dt_util.now()
            for lesson in sorted(_lessons(data), key=lambda r: (str(r.get("date")), _lesson_time(r, "timeStartObject"))):
                d = _date(lesson.get("date"))
                t = _lesson_time(lesson, "timeStartObject")
                if not d or not t:
                    continue
                try:
                    start = datetime.fromisoformat(f"{d.isoformat()}T{t}").replace(tzinfo=dt_util.DEFAULT_TIME_ZONE)
                except ValueError:
                    continue
                if start >= now:
                    return _lesson_row(lesson)["fach"]
            return None
        if key == "lessons_today":
            return len(_days(data).get(dt_util.now().date().isoformat(), []))
        if key == "lesson_contents_today":
            return sum(bool(r["inhalt"]) for r in _days(data).get(dt_util.now().date().isoformat(), []))
        if key == "schedule_next_5_days":
            return sum(map(len, _days(data).values()))
        return None

    @property
    def extra_state_attributes(self):
        data = self.coordinator.data or {}
        key = self._key
        if key in ("messages_total", "messages_unread", "last_message"):
            messages = _message_rows(data)
            if key == "messages_unread":
                messages = [m for m in messages if self.coordinator.message_is_unread(m)]
            if key == "last_message":
                messages = [m for m in [_last(messages, ("timeSent", "date"))] if m]
            return {"nachrichten": [{"id": m.get("id"), "betreff": m.get("subject"), "absender": m.get("fromName") or m.get("sender"), "datum": m.get("timeSent"), "text": _quill_to_text(m.get("text"))[:300]} for m in messages[:8]]}
        if key in ("schedule_next_5_days", "schedule"):
            result = {"von": data.get("schedule_start"), "bis": data.get("schedule_end")}
            if key == "schedule_next_5_days":
                result["tage"] = _days(data)
            return result
        if key == "lesson_contents_today":
            return {"inhalte": [{"fach": r["fach"], "beginn": r["beginn"], "ende": r["ende"], "inhalt": r["inhalt"]} for r in _days(data).get(dt_util.now().date().isoformat(), []) if r["inhalt"]]}
        if key in ("absences", "absences_unexcused", "late_arrivals", "absence_percentage"):
            raw = data.get("absences")
            if not isinstance(raw, dict):
                return {}
            stats = raw.get("statistics") if isinstance(raw.get("statistics"), dict) else {}
            groups = absence_groups(raw)
            if key == "absences_unexcused":
                groups = [g for g in groups if g["justified"] != 2]
            return {
                "entschuldigt": stats.get("justified"),
                "nicht_entschuldigt": stats.get("notJustified"),
                "verspaetungen": stats.get("delayed"),
                "prozent": stats.get("percentage"),
                "vorgemerkt": len(raw.get("futureAbsences") or []),
                "tage": [
                    {
                        "datum": g["date"],
                        "status": g["status"],
                        "stunden": g["lessons"],
                        "minuten": g["minutes"],
                        "bemerkung": g["note"] or g["reason"] or "",
                    }
                    for g in groups[:20]
                ],
            }
        if key == "last_entry":
            row = _last(_entry_rows(data), ("date", "createdTimeStamp", "created"))
            if not row:
                return {}
            comps = _competences(row)
            points, points_text = _points_summary(comps)
            return {
                "art": row["_kind"],
                "fach": row.get("fach"),
                "datum": row.get("date"),
                "titel": _grade_title(row) if row["_kind"] == "bewertung" else row.get("typeName"),
                "beschreibung": str(row.get("description") or row.get("note") or "")[:500],
                "punkte": points,
                "punkte_text": points_text,
                "kompetenzen": comps,
                "eingetragen": row.get("created"),
            }
        if key in ("next_homework", "next_exam", "next_homework_date", "next_exam_date"):
            rows = _task_rows(data, key in ("next_homework", "next_homework_date"))
            return {"fach": rows[0].get("label"), "faellig": rows[0].get("deadline"), "beschreibung": str(rows[0].get("subtitle") or "")[:500]} if rows else {}
        if key == "last_grade":
            row = _last(_grade_rows(data), ("date", "createdAt", "created"))
            if not row:
                return {}
            rating, _ = _find_rating(row)
            comps = _competences(row)
            points, points_text = _points_summary(comps)
            return {
                "fach": row.get("fach"),
                "datum": row.get("date"),
                "titel": _grade_title(row),
                "beschreibung": str(row.get("note") or row.get("description") or "")[:500],
                "punkte": points,
                "punkte_text": points_text,
                "note": rating,
                "note_numerisch": _numeric(rating),
                "art": row.get("typeName") or row.get("type"),
                "gewicht": row.get("weight"),
                "kompetenzen": comps,
            }
        if key == "last_observation":
            row = _last(_observation_rows(data), ("date", "created"))
            if not row:
                return {}
            return {
                "fach": row.get("fach"),
                "datum": row.get("date"),
                "art": row.get("typeName"),
                "bewertung": row.get("_rating"),
                "bewertung_numerisch": _numeric(row.get("_rating")),
                "bewertung_feld": row.get("_rating_field"),
                "kompetenzen": _competences(row),
                "beschreibung": str(row.get("note") or row.get("description") or "")[:500],
                "eingetragen": row.get("created"),
                # Rohdaten zur Analyse, falls die Bewertung unter einem unbekannten Feld steckt.
                "rohdaten": {k: v for k, v in row.items() if not str(k).startswith("_")},
            }
        return {}


class SubjectAverageSensor(CoordinatorEntity[DigitalesRegisterCoordinator], SensorEntity):
    """Semester average of one subject (attributes: year average, counts)."""

    _attr_has_entity_name = True
    _attr_entity_registry_enabled_default = False
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_icon = "mdi:book-education-outline"
    _attr_translation_key = "subject_average"

    def __init__(self, coordinator, entry_id: str, subject_id: str, subject_name: str) -> None:
        super().__init__(coordinator)
        self._subject_id = subject_id
        self._attr_unique_id = f"{entry_id}_subject_{subject_id}_average"
        self._attr_translation_placeholders = {"subject": subject_name}
        self._attr_device_info = coordinator.device_info

    def _row(self) -> dict:
        for row in _subject_rows(self.coordinator.data or {}):
            if str(subject_row_id(row)) == self._subject_id:
                return row
        return {}

    @property
    def native_value(self):
        value = _numeric(self._row().get("averageSemester"))
        # 0 means "no grade yet" in the register.
        return value if value else None

    @property
    def extra_state_attributes(self):
        row = self._row()
        year = _numeric(row.get("averageYear"))
        return {
            "fach": subject_row_name(row) if row else None,
            "jahresdurchschnitt": year if year else None,
            "bewertungen": len(row.get("grades") or []),
            "beobachtungen": row.get("countObservations"),
            "abwesenheiten": row.get("absences"),
        }
