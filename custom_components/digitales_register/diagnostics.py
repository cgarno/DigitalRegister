"""Diagnostics download: Settings → Devices & services → Digitales Register → ⋮ → Download diagnostics."""
from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME
from homeassistant.core import HomeAssistant

from .const import CONF_BASE_URL, CONF_CHILD_NAME, CONF_STUDENT_ID

# Credentials, the school address, person IDs, names and free texts about the
# child are replaced by **REDACTED**. async_redact_data matches exact key names
# (at any depth), so the raw API key names are listed as well. What stays:
# structure, entry IDs, dates, subjects, counts and ratings — enough to find
# unknown fields without exposing who it is about.
TO_REDACT = {
    # credentials / account / school
    CONF_PASSWORD,
    CONF_BASE_URL,
    CONF_USERNAME,
    "password",
    "username",
    "email",
    "mail",
    "phone",
    "address",
    "birthday",
    "dateOfBirth",
    "taxCode",
    "fiscalCode",
    "codiceFiscale",
    "twoFactor",
    # names of the child, teachers, senders
    CONF_CHILD_NAME,
    CONF_STUDENT_ID,
    "child_name",
    "studentId",
    "student",
    "userId",
    "fromUserId",
    "toUserId",
    "teacherId",
    "created",
    "firstName",
    "lastName",
    "fullName",
    "name_full",
    "fromName",
    "sender",
    "teacher",
    "teachers",
    "reason_user",
    "originalName",
    # personal free text and files
    "title",
    "subTitle",
    "subtitle",
    "description",
    "cancelledDescription",
    "reason_signature",
    "selfdecl_input",
    "note",
    "reason",
    "comment",
    "file",
    "link",
}


async def async_get_config_entry_diagnostics(hass: HomeAssistant, entry: ConfigEntry) -> dict[str, Any]:
    coordinator = entry.runtime_data
    data = coordinator.data or {}
    return async_redact_data(
        {
            "entry": {
                "version": entry.version,
                "data": dict(entry.data),
                "options": dict(entry.options),
            },
            "coordinator": {
                "last_update_success": coordinator.last_update_success,
                "update_interval_minutes": (
                    coordinator.update_interval.total_seconds() / 60 if coordinator.update_interval else None
                ),
                "quiet_reason": coordinator.quiet_reason,
                "has_student_id": bool(coordinator.student_id),
                "cached_subject_details": len(coordinator._subject_detail_cache),
            },
            # Raw API responses – the most useful part for finding unknown fields.
            "api": {
                "subjects": data.get("subjects"),
                "subject_details": data.get("subject_details"),
                "observation_details": data.get("observation_details"),
                "notifications": data.get("notifications"),
                "absences": data.get("absences"),
                "dashboard": data.get("dashboard"),
                "calendar_lessons": (data.get("calendar_lessons") or [])[:20],
                "messages": [
                    {k: v for k, v in m.items() if k not in ("text", "subject")}
                    for m in (data.get("messages") or [])[:10]
                    if isinstance(m, dict)
                ],
            },
        },
        TO_REDACT,
    )
