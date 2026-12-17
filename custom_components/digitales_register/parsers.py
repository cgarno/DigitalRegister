"""Pure parsing helpers for Digitales Register API responses.

Nothing in here talks to Home Assistant or the network, so everything can be
unit tested with recorded (anonymised) API responses.
"""
from __future__ import annotations

import json
from typing import Any

_CANCEL_KEYS = ("cancelled", "canceled", "isCancelled", "isCanceled", "lessonCancelled", "eliminated", "dropped")

def _extract_calendar_lessons(data: Any) -> list[dict[str, Any]]:
    """Recursively extract lesson objects from the nested calendar response."""
    lessons: list[dict[str, Any]] = []

    def walk(value: Any) -> None:
        if isinstance(value, dict):
            if value.get("isLesson") == 1 and isinstance(value.get("lesson"), dict):
                lessons.append(value["lesson"])
                return
            for child in value.values():
                walk(child)
        elif isinstance(value, list):
            for child in value:
                walk(child)

    walk(data)

    unique: dict[str, dict[str, Any]] = {}
    for lesson in lessons:
        key = "|".join(
            [
                str(lesson.get("date", "")),
                str(lesson.get("ttcid", "")),
                str(lesson.get("id", "")),
                str(lesson.get("hour", "")),
                str((lesson.get("subject") or {}).get("id", "")),
            ]
        )
        unique[key] = lesson

    return sorted(
        unique.values(),
        key=lambda item: (
            str(item.get("date") or "9999-12-31"),
            int(item.get("timeStart") or 0),
            int(item.get("hour") or 0),
        ),
    )


def _quill_to_text(value: Any) -> str:
    """Convert the Quill JSON used by messages into plain text."""
    if value is None:
        return ""
    if isinstance(value, dict):
        data = value
    elif isinstance(value, str):
        try:
            data = json.loads(value)
        except (TypeError, ValueError, json.JSONDecodeError):
            return value
    else:
        return str(value)

    ops = data.get("ops") if isinstance(data, dict) else None
    if not isinstance(ops, list):
        return value if isinstance(value, str) else ""

    parts: list[str] = []
    for op in ops:
        if not isinstance(op, dict):
            continue
        insert = op.get("insert")
        if isinstance(insert, str):
            parts.append(insert)
        elif isinstance(insert, dict):
            # Preserve a visible placeholder for embedded Quill content.
            parts.append("[Anhang/Inhalt]")
    return "".join(parts).strip()


def _message_is_unread(message: dict[str, Any]) -> bool:
    read = message.get("timeRead") or message.get("read") or message.get("isRead")
    return not bool(read)


def _message_event_data(message: dict[str, Any], entry_id: str, child_name: str) -> dict[str, Any]:
    attachments = []
    for item in message.get("submissions", []) if isinstance(message.get("submissions"), list) else []:
        if not isinstance(item, dict):
            continue
        attachments.append(
            {
                "id": item.get("id"),
                "name": item.get("originalName") or item.get("file"),
                "type": item.get("typeName") or item.get("type"),
                "file": item.get("file"),
                "downloadable": bool(item.get("isDownloadable")),
            }
        )

    return {
        "entry_id": entry_id,
        "child_name": child_name,
        "message_id": message.get("id"),
        "subject": message.get("subject") or "",
        "sender": message.get("fromName") or message.get("sender") or "",
        "time_sent": message.get("timeSent") or message.get("date"),
        "text": _quill_to_text(message.get("text")),
        "response_required": bool(message.get("responseRequired") or message.get("needsResponse")),
        "signature_required": bool(message.get("signatureRequired") or message.get("needsSignature")),
        "attachments": attachments,
    }


def _grade_key(subject_id: Any, grade: dict[str, Any]) -> str:
    if grade.get("id") not in (None, ""):
        return f"{subject_id}:{grade.get('id')}"
    return "|".join(
        [
            str(subject_id),
            str(grade.get("date") or grade.get("createdAt") or ""),
            str(grade.get("grade") or grade.get("value") or grade.get("displayValue") or grade.get("name") or ""),
            str(grade.get("typeName") or grade.get("type") or ""),
        ]
    )


def _observation_key(subject_id: Any, observation: dict[str, Any]) -> str:
    if observation.get("id") not in (None, ""):
        return f"{subject_id}:{observation.get('id')}"
    return "|".join(
        [
            str(subject_id),
            str(observation.get("date") or ""),
            str(observation.get("typeName") or ""),
            str(observation.get("note") or ""),
        ]
    )


def _message_id(message: dict[str, Any]) -> str:
    value = message.get("id")
    return "" if value in (None, "") else str(value)


# Field names under which Digitales Register (or its getObservation endpoint)
# may deliver a numeric/short rating. The real getObservation response is not
# documented yet, so we check a broad list defensively instead of guessing one.
_RATING_KEYS = (
    "grade",
    "gradeValue",
    "gradeFormatted",
    "gradeName",
    "displayValue",
    "value",
    "points",
    "score",
    "rating",
    "mark",
    "evaluation",
    "level",
    "stars",
)
_RATING_NESTED_KEYS = ("name", "value", "grade", "displayValue", "text")


def _rating_from_value(value: Any) -> Any:
    if value in (None, "") or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return value
    if isinstance(value, str):
        text = value.strip()
        return text or None
    if isinstance(value, dict):
        for key in _RATING_NESTED_KEYS:
            found = _rating_from_value(value.get(key))
            if found is not None:
                return found
    return None


def _find_rating(*sources: Any) -> tuple[Any, str | None]:
    """Return (rating, field_name) from the first source that carries one."""
    for source in sources:
        if not isinstance(source, dict):
            continue
        for key in _RATING_KEYS:
            found = _rating_from_value(source.get(key))
            if found is not None:
                return found, key
    return None, None


# Competence ratings are shown as dots in the register (seen: 6 dots, "5.00" = 5 of 6).
COMPETENCE_MAX_POINTS = 6


def _format_points(value: float) -> str:
    return str(int(value)) if float(value).is_integer() else f"{value:g}"


def _competences(*sources: Any) -> list[dict[str, Any]]:
    """Collect competence ratings linked to a grade (``grades[].competences``)."""
    result: list[dict[str, Any]] = []
    for source in sources:
        if not isinstance(source, dict):
            continue
        for item in source.get("competences") or []:
            if not isinstance(item, dict):
                continue
            rating, _ = _find_rating(item)
            points = _numeric(rating)
            result.append(
                {
                    "name": item.get("typeName") or item.get("name") or item.get("title"),
                    "rating": rating,
                    "points": points,
                    "max_points": COMPETENCE_MAX_POINTS if points is not None else None,
                    "points_text": (
                        f"{_format_points(points)}/{COMPETENCE_MAX_POINTS}" if points is not None else None
                    ),
                    "note": item.get("note") or item.get("description"),
                }
            )
        if result:
            break
    return result


def _points_summary(competences: list[dict[str, Any]]) -> tuple[float | None, str | None]:
    """Average points and a short text like "5/6" (or "5/6, 4/6" for several)."""
    rated = [c for c in competences if c.get("points") is not None]
    if not rated:
        return None, None
    avg = sum(c["points"] for c in rated) / len(rated)
    return round(avg, 2), ", ".join(c["points_text"] for c in rated)


def _numeric(value: Any) -> float | None:
    if isinstance(value, bool) or value in (None, ""):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    try:
        return float(str(value).strip().replace(",", "."))
    except (TypeError, ValueError):
        return None


def _index_detail_entries(
    subject_details: list[dict[str, Any]], field: str
) -> dict[str, tuple[Any, str | None, dict[str, Any]]]:
    """Map entry id -> (subject_id, subject_name, entry) for grades/observations."""
    index: dict[str, tuple[Any, str | None, dict[str, Any]]] = {}
    for subject_data in subject_details:
        detail = subject_data.get("detail") or {}
        entries = detail.get(field) if isinstance(detail, dict) else None
        for entry in entries if isinstance(entries, list) else []:
            if isinstance(entry, dict) and entry.get("id") not in (None, ""):
                index[str(entry["id"])] = (
                    subject_data.get("subject_id"),
                    subject_data.get("subject_name"),
                    entry,
                )
    return index


def _observation_event(
    *,
    entry_id: str,
    child_name: str,
    student_id: str,
    subject_id: Any,
    subject: Any,
    observation_id: Any,
    notification: dict[str, Any] | None,
    detail_entry: dict[str, Any] | None,
    fetched: dict[str, Any] | None,
) -> dict[str, Any]:
    """Merge notification, subject_detail and getObservation into one event."""
    notification = notification or {}
    detail_entry = detail_entry or {}
    fetched = fetched or {}
    parts = _notification_title_parts(notification)
    rating, rating_field = _find_rating(fetched, detail_entry)
    obs_type = (
        fetched.get("typeName")
        or detail_entry.get("typeName")
        or (parts[2] if len(parts) > 2 else None)
        or "Beobachtung"
    )
    note = (
        fetched.get("note")
        or detail_entry.get("note")
        or notification.get("subTitle")
        or ""
    )
    return {
        "entry_id": entry_id,
        "child_name": child_name,
        "student_id": student_id,
        "subject_id": subject_id,
        "subject": subject or (parts[1] if len(parts) > 1 else None),
        "observation_id": fetched.get("id") or detail_entry.get("id") or observation_id,
        "date": fetched.get("date")
        or detail_entry.get("date")
        or notification.get("timeScheduled")
        or notification.get("timeSent"),
        "type": obs_type,
        # Numeric/short rating if the register delivers one (e.g. 8, "7/10", "+").
        "rating": rating,
        "rating_numeric": _numeric(rating),
        "rating_field": rating_field,
        "competences": _competences(fetched, detail_entry),
        "note": note,
        "created": fetched.get("created") or detail_entry.get("created") or notification.get("timeSent"),
        "teacher_id": fetched.get("teacherId")
        or detail_entry.get("teacherId")
        or notification.get("fromUserId"),
        "notification_id": notification.get("id"),
        "notification_title": notification.get("title") or "",
        "raw": {
            "notification": notification or None,
            "subject_detail": detail_entry or None,
            "observation": fetched or None,
        },
    }


def _homework_key(item: dict[str, Any]) -> str:
    """Return a stable key for a dashboard homework item."""
    if item.get("id") not in (None, ""):
        return str(item.get("id"))
    return "|".join(
        [
            str(item.get("date") or ""),
            str(item.get("deadline") or ""),
            str(item.get("label") or ""),
            str(item.get("subtitle") or item.get("title") or ""),
        ]
    )


def _dashboard_homeworks(dashboard: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Flatten homework entries from the dashboard and retain their dashboard date."""
    rows: list[dict[str, Any]] = []
    for day in dashboard if isinstance(dashboard, list) else []:
        if not isinstance(day, dict):
            continue
        for item in day.get("items", []) if isinstance(day.get("items"), list) else []:
            if not isinstance(item, dict):
                continue
            if item.get("homework") != 1 and str(item.get("type") or "").lower() != "homework":
                continue
            row = dict(item)
            row.setdefault("date", day.get("date"))
            rows.append(row)
    return rows


def _homework_event_data(
    item: dict[str, Any],
    entry_id: str,
    child_name: str,
    student_id: str,
) -> dict[str, Any]:
    submissions = []
    raw_submissions = item.get("gradeGroupSubmissions")
    for submission in raw_submissions if isinstance(raw_submissions, list) else []:
        if not isinstance(submission, dict):
            continue
        submissions.append(
            {
                "id": submission.get("id"),
                "title": submission.get("title"),
                "type": submission.get("type"),
                "type_name": submission.get("typeName"),
                "file": submission.get("file"),
                "original_name": submission.get("originalName"),
                "link": submission.get("link"),
                "text": submission.get("text"),
                "is_downloadable": submission.get("isDownloadable"),
            }
        )

    return {
        "entry_id": entry_id,
        "child_name": child_name,
        "student_id": student_id,
        "homework_id": item.get("id"),
        "category": item.get("category"),
        "subject": item.get("label"),
        "title": item.get("title") or "Hausaufgabe",
        "description": item.get("subtitle") or "",
        "date": item.get("date"),
        "deadline": item.get("deadline"),
        "deadline_formatted": item.get("deadlineFormatted"),
        "deadline_start": item.get("deadlineStart"),
        "deadline_start_formatted": item.get("deadlineStartFormatted"),
        "checked": item.get("checked"),
        "done": item.get("done"),
        "submission_allowed": item.get("submissionAllowed"),
        "submission_resigned": item.get("submissionResigned"),
        "submission_is_now_in_overtime": item.get("submissionIsNowInOvertime"),
        "submissions": submissions,
        "raw": item,
    }

def _notification_id(notification: dict[str, Any]) -> str:
    return str(notification.get("id") or "")


def _notification_title_parts(notification: dict[str, Any]) -> list[str]:
    title = str(notification.get("title") or "")
    return [part.strip() for part in title.split("·") if part.strip()]


def _dashboard_item_by_id(dashboard: list[dict[str, Any]], object_id: Any) -> dict[str, Any]:
    if object_id in (None, ""):
        return {}
    wanted = str(object_id)
    for day in dashboard if isinstance(dashboard, list) else []:
        if not isinstance(day, dict):
            continue
        for item in day.get("items", []) if isinstance(day.get("items"), list) else []:
            if isinstance(item, dict) and str(item.get("id")) == wanted:
                row = dict(item)
                row.setdefault("date", day.get("date"))
                return row
    return {}


def _grade_event_from_notification(
    notification: dict[str, Any],
    dashboard: list[dict[str, Any]],
    entry_id: str,
    child_name: str,
    student_id: str,
    detail_match: tuple[Any, str | None, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Build a grade event and merge the numeric grade from subject_detail."""
    item = _dashboard_item_by_id(dashboard, notification.get("objectId"))
    detail_subject_id, detail_subject_name, detail_grade = detail_match or (None, None, {})
    parts = _notification_title_parts(notification)
    subject = item.get("label") or (parts[1] if len(parts) > 1 else None) or detail_subject_name
    topic = (
        item.get("subtitle")
        or (parts[2] if len(parts) > 2 else None)
        or detail_grade.get("name")
    )
    # The dashboard often reports grade=null; subject_detail carries the real value.
    actual_value, _ = _find_rating(item, detail_grade)
    narrative = (
        notification.get("subTitle")
        or detail_grade.get("description")
        or detail_grade.get("note")
        or item.get("description")
        or item.get("comment")
    )
    competences = _competences(detail_grade, item)
    points, points_text = _points_summary(competences)
    if actual_value not in (None, ""):
        display_value = actual_value
    elif points_text:
        display_value = points_text
    else:
        display_value = narrative or topic

    return {
        "entry_id": entry_id,
        "child_name": child_name,
        "student_id": student_id,
        "subject_id": item.get("subjectId") or detail_subject_id,
        "subject": subject,
        "grade_id": notification.get("objectId") or item.get("id"),
        "date": notification.get("timeScheduled") or notification.get("timeSent") or item.get("date"),
        # Keep value backwards-compatible for existing HA automations. Digitales
        # Register often publishes descriptive assessments with grade=null.
        "value": display_value,
        "actual_value": actual_value,
        "rating_numeric": _numeric(actual_value),
        "topic": topic,
        "type": detail_grade.get("typeName") or detail_grade.get("type") or item.get("title") or "Bewertung",
        "weight": item.get("weight") or detail_grade.get("weight"),
        "competences": competences,
        "points": points,
        "points_text": points_text,
        "max_points": COMPETENCE_MAX_POINTS if points is not None else None,
        "note": narrative or "",
        "description": narrative or "",
        "notification_title": notification.get("title") or "",
        "notification_id": notification.get("id"),
        "time_sent": notification.get("timeSent"),
        "raw": {"notification": notification, "dashboard_item": item, "subject_detail": detail_grade or None},
    }


def _lesson_slot(lesson: dict[str, Any]) -> str:
    start = lesson.get("timeStartObject") or {}
    start_text = str(start.get("text") or "")[:5] if isinstance(start, dict) else ""
    return f"{str(lesson.get('date') or '')[:10]}|{lesson.get('hour') or start_text or lesson.get('timeStart') or ''}"


def _lesson_snapshot(lesson: dict[str, Any]) -> dict[str, Any]:
    subject = lesson.get("subject") if isinstance(lesson.get("subject"), dict) else {}
    teachers = sorted(
        " ".join(str(t.get(k) or "") for k in ("firstName", "lastName")).strip()
        for t in lesson.get("teachers") or []
        if isinstance(t, dict)
    )
    start = lesson.get("timeStartObject") or {}
    end = lesson.get("timeEndObject") or {}
    rooms = lesson.get("rooms") or lesson.get("room")
    return {
        "date": str(lesson.get("date") or "")[:10],
        "hour": lesson.get("hour"),
        "start": str(start.get("text") or "")[:5] if isinstance(start, dict) else "",
        "end": str(end.get("text") or "")[:5] if isinstance(end, dict) else "",
        "subject": subject.get("name"),
        "teachers": [t for t in teachers if t],
        "substitute": bool(lesson.get("isSubstitute")),
        "cancelled": any(bool(lesson.get(k)) for k in _CANCEL_KEYS),
        "room": json.dumps(rooms, sort_keys=True, default=str) if rooms not in (None, "", []) else None,
    }


def _schedule_changes(
    previous: dict[str, dict[str, Any]],
    current: dict[str, dict[str, Any]],
    first_date: str,
    last_date: str,
) -> list[dict[str, Any]]:
    """Compare two lesson snapshots (slot -> snapshot) within a date window."""
    changes: list[dict[str, Any]] = []
    for slot in sorted(set(previous) | set(current)):
        old = previous.get(slot)
        new = current.get(slot)
        day = (new or old or {}).get("date") or ""
        if not (first_date <= day <= last_date):
            continue
        if old == new:
            continue
        if old and not new:
            kind = "cancelled"
        elif new and not old:
            kind = "added"
        elif new.get("cancelled") and not old.get("cancelled"):
            kind = "cancelled"
        elif new.get("substitute") and not old.get("substitute") or new.get("teachers") != old.get("teachers"):
            kind = "substitution"
        elif new.get("subject") != old.get("subject"):
            kind = "subject_changed"
        elif new.get("room") != old.get("room"):
            kind = "room_changed"
        else:
            kind = "changed"
        changes.append({"change": kind, "slot": slot, "date": day, "before": old, "after": new})
    return changes


def _dashboard_exams(dashboard: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Dashboard tasks that are not homework (tests, Schularbeiten, ...)."""
    rows: list[dict[str, Any]] = []
    for day in dashboard if isinstance(dashboard, list) else []:
        if not isinstance(day, dict):
            continue
        for item in day.get("items", []) if isinstance(day.get("items"), list) else []:
            if not isinstance(item, dict) or str(item.get("type") or "") != "gradeGroup":
                continue
            if item.get("homework") in (1, True, "1"):
                continue
            row = dict(item)
            row.setdefault("date", day.get("date"))
            rows.append(row)
    return rows


# ``justified`` in /api/student/dashboard/absences. 2 is confirmed by the
# statistics (all entries 2, statistics.justified == counter); 1 and 3 follow the
# web app's three states and still need confirmation.
ABSENCE_JUSTIFIED_TEXT = {
    1: "noch nicht entschuldigt",
    2: "entschuldigt",
    3: "nicht entschuldigt",
}


def absence_groups(absences: Any) -> list[dict[str, Any]]:
    """Absence days from the dashboard/absences response (newest first)."""
    rows = absences.get("absences") if isinstance(absences, dict) else absences
    result: list[dict[str, Any]] = []
    for group in rows if isinstance(rows, list) else []:
        if not isinstance(group, dict):
            continue
        entries = [e for e in group.get("group") or [] if isinstance(e, dict)]
        try:
            justified = int(group.get("justified")) if group.get("justified") is not None else None
        except (TypeError, ValueError):
            justified = None
        minutes = sum(int(e.get("minutes") or 0) for e in entries)
        hours = sorted({e.get("hour") for e in entries if e.get("hour") is not None})
        result.append(
            {
                "key": f"{group.get('date')}|" + ",".join(sorted(str(e.get("id")) for e in entries)),
                "date": group.get("date"),
                "lessons": len(entries),
                "hours": hours,
                "minutes": minutes,
                "whole_lessons": sum(1 for e in entries if e.get("wholeLessonAbsence")),
                "late_minutes": sum(int(e.get("minutes_begin") or 0) for e in entries),
                "early_leave_minutes": sum(int(e.get("minutes_end") or 0) for e in entries),
                "justified": justified,
                "status": ABSENCE_JUSTIFIED_TEXT.get(justified, "unbekannt"),
                "note": group.get("note") or "",
                "reason": group.get("reason"),
                "reason_user": group.get("reason_user"),
                "reason_timestamp": group.get("reason_timestamp"),
                "self_declaration_id": group.get("selfdecl_id"),
                "raw": group,
            }
        )
    result.sort(key=lambda r: str(r.get("date") or ""), reverse=True)
    return result



# --- Setup helpers -----------------------------------------------------------

def normalize_base_url(value: str) -> str:
    """Turn what a user types into the API base URL of a school instance.

    Accepted: "meineschule", "meineschule.digitalesregister.it", "https://meineschule.digitalesregister.it",
    ".../v2", ".../v2/#student/dashboard" and the like. Returns e.g.
    "https://meineschule.digitalesregister.it/v2". Raises ValueError for empty input.
    """
    text = str(value or "").strip()
    if not text:
        raise ValueError("empty")
    if "://" not in text:
        if "." not in text and "/" not in text:
            text = f"{text}.digitalesregister.it"
        text = f"https://{text}"
    scheme, _, rest = text.partition("://")
    scheme = scheme.lower()
    if scheme == "http":
        scheme = "https"  # the register is only served via HTTPS
    host, _, path = rest.partition("/")
    host = host.strip().lower()
    if not host:
        raise ValueError("no host")
    # Cut fragments/queries and keep only the path up to and including /v2.
    path = path.split("#", 1)[0].split("?", 1)[0].strip("/")
    segments = [s for s in path.split("/") if s]
    if "v2" in segments:
        segments = segments[: segments.index("v2") + 1]
    else:
        segments = [s for s in segments if s not in ("login", "api")]
        segments.append("v2")
    return f"{scheme}://{host}/" + "/".join(segments)


# --- Subject detail cache ------------------------------------------------------

def subject_rows(subjects: Any) -> list[dict[str, Any]]:
    rows = subjects.get("subjects") if isinstance(subjects, dict) else None
    return [r for r in rows if isinstance(r, dict)] if isinstance(rows, list) else []


def subject_row_id(row: dict[str, Any]) -> Any:
    subject = row.get("subject") if isinstance(row.get("subject"), dict) else {}
    return row.get("subjectId") or subject.get("id")


def subject_row_name(row: dict[str, Any]) -> str:
    subject = row.get("subject") if isinstance(row.get("subject"), dict) else {}
    return str(subject.get("name") or subject_row_id(row) or "")


def subject_has_detail(row: dict[str, Any]) -> bool:
    """The overview tells whether detailed educational data exists."""
    def count(key: str) -> int:
        try:
            return int(row.get(key) or 0)
        except (TypeError, ValueError):
            return 0

    return bool(row.get("grades")) or any(
        count(k) > 0 for k in ("countObservations", "countCompetences", "countDescriptions")
    )


def subject_signature(row: dict[str, Any]) -> str:
    """Fingerprint of an all_subjects row; changes when grades/counts change."""
    return json.dumps(row, sort_keys=True, default=str)


# --- Lessons -----------------------------------------------------------------

def has_lessons_on(calendar_lessons: list[dict[str, Any]], day: str) -> bool:
    """True if the calendar contains a real lesson (not a break) on ``day``."""
    for lesson in calendar_lessons:
        if str(lesson.get("date") or "")[:10] != day:
            continue
        subject = lesson.get("subject") if isinstance(lesson.get("subject"), dict) else {}
        if subject.get("name") and subject.get("name") != "Pause":
            return True
    return False


def child_name_from_profile(profile: dict[str, Any]) -> str:
    """Child name from a parent profile name like "Eltern-Account 1 Nachname Vorname".

    Observed for parent accounts (roleName "Eltern"): one login per child. The
    register puts the family name first; we drop it and return the first name(s).
    """
    name = str((profile or {}).get("name") or "").strip()
    parts = name.split()
    if len(parts) >= 3 and parts[0].lower().startswith("eltern") and parts[1].isdigit():
        rest = parts[2:]
        # "Nachname Vorname1 Vorname2" -> "Vorname1 Vorname2"
        return " ".join(rest[1:]) if len(rest) > 1 else rest[0]
    return ""
