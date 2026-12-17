"""Shared fixtures. Run with: pytest tests (needs pytest-homeassistant-custom-component)."""
from __future__ import annotations

import copy
from typing import Any
from unittest.mock import patch

import pytest

from custom_components.digitales_register.const import DOMAIN

pytest_plugins = ["pytest_homeassistant_custom_component"]

TODAY = "2026-12-07"  # a Monday; tests freeze time to this day

# Anonymised API responses in the shape seen in the DevTools captures (docs/).
DASHBOARD = [
    {
        "date": "2026-12-09",
        "items": [
            {
                "id": 127,
                "type": "gradeGroup",
                "title": "Hausaufgabe",
                "subtitle": "Seite 12 lesen",
                "label": "DEU",
                "homework": 1,
                "deadline": "2026-12-09 08:00:00",
                "deadlineFormatted": "Mittwoch, 09.12.2026, 08:00",
            },
            {
                "id": 300,
                "type": "gradeGroup",
                "title": "Schularbeit",
                "subtitle": "Bruchrechnen",
                "label": "MAT",
                "homework": 0,
                "deadline": "2026-12-09 10:00:00",
            },
        ],
    }
]


def lesson(day: str, hour: int, subject: str, start: str, end: str) -> dict[str, Any]:
    return {
        "isLesson": 1,
        "lesson": {
            "id": hour,
            "date": day,
            "hour": hour,
            "timeStart": hour,
            "timeStartObject": {"text": start},
            "timeEndObject": {"text": end},
            "subject": {"id": hour, "name": subject},
            "teachers": [{"firstName": "Anna", "lastName": "Lehrerin"}],
            "rooms": [{"name": "1A"}],
        },
    }


CALENDAR = {
    "2026-12-07": {"1": lesson("2026-12-07", 1, "MAT", "07:45", "08:35")},
    "2026-12-08": {"1": lesson("2026-12-08", 1, "DEU", "07:45", "08:35")},
}

ABSENCES = {
    "statistics": {"counter": 3, "justified": 3, "notJustified": 0, "delayed": 1, "percentage": "1,5"},
    "absences": [
        {
            "date": "2026-11-20",
            "justified": 2,
            "note": "krank",
            "group": [{"id": 1, "hour": 1, "minutes": 50}, {"id": 2, "hour": 2, "minutes": 50}],
        }
    ],
    "futureAbsences": [],
}

MESSAGES = [
    {"id": 11, "subject": "Elternabend", "fromName": "Direktion", "timeSent": "2026-12-01 10:00:00", "timeRead": "2026-12-01 12:00:00", "text": "{\"ops\":[{\"insert\":\"Hallo\"}]}"},
]

SUBJECTS = {
    "subjects": [
        {
            "subject": {"id": 2, "name": "MAT"},
            "subjectId": 2,
            "grades": [{"id": 900, "grade": "8", "date": "2026-11-10", "name": "Test 1"}],
            "averageSemester": "8,00",
            "averageYear": 0,
            "countObservations": 0,
            "countCompetences": 0,
            "countDescriptions": 0,
            "student": {"id": "4000", "firstName": "Kind", "lastName": "Muster"},
        },
        {
            "subject": {"id": 3, "name": "DEU"},
            "subjectId": 3,
            "grades": [],
            "averageSemester": 0,
            "averageYear": 0,
            "countObservations": 0,
            "countCompetences": 0,
            "countDescriptions": 0,
        },
    ],
    "averageSemester": "8,00",
    "averageYear": "",
}

SUBJECT_DETAIL = {
    2: {"grades": [{"id": 900, "grade": "8", "date": "2026-11-10", "name": "Test 1", "typeName": "Schularbeit"}], "observations": []},
}


class FakeApi:
    """Stands in for DigitalesRegisterApi; responses can be changed per test."""

    instances: list[FakeApi] = []

    def __init__(self, session=None, base_url="https://meineschule.digitalesregister.it/v2", username="u", password="p"):
        self.base_url = base_url
        self.username = username
        self.password = password
        self.dashboard = copy.deepcopy(DASHBOARD)
        self.calendar = copy.deepcopy(CALENDAR)
        self.absences = copy.deepcopy(ABSENCES)
        self.messages = copy.deepcopy(MESSAGES)
        self.notifications: list[dict[str, Any]] = []
        self.subjects = copy.deepcopy(SUBJECTS)
        self.details = copy.deepcopy(SUBJECT_DETAIL)
        self.detail_calls: list[Any] = []
        self.marked: list[Any] = []
        self.fail_login = False
        FakeApi.instances.append(self)

    async def async_login(self):
        from custom_components.digitales_register.api import DigitalesRegisterAuthError

        if self.fail_login or self.password == "wrong":
            raise DigitalesRegisterAuthError("nope")

    async def async_get_dashboard(self):
        return self.dashboard

    async def async_get_calendar(self, start_date):
        return self.calendar

    async def async_get_absences(self):
        return self.absences

    async def async_get_lessons(self):
        return []

    async def async_get_messages(self):
        return self.messages

    async def async_get_unread_notifications(self):
        return self.notifications

    async def async_get_subjects(self, student_id):
        return self.subjects

    async def async_get_subject_detail(self, student_id, subject_id):
        self.detail_calls.append(subject_id)
        return self.details.get(int(subject_id), {"grades": [], "observations": []})

    async def async_get_observation(self, observation_id):
        return {}

    async def async_get_grade(self, grade_id):
        return {}

    student_id = "4000"

    async def async_get_student_id(self):
        return self.student_id

    async def async_get_profile(self):
        return {"roleName": "Eltern", "name": "Eltern-Account 1 Muster Kind Maria"}

    async def async_mark_message_read(self, message_id):
        self.marked.append(message_id)
        return {"success": True}


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    yield


@pytest.fixture
def fake_api():
    FakeApi.instances.clear()
    with patch("custom_components.digitales_register.DigitalesRegisterApi", FakeApi), patch(
        "custom_components.digitales_register.config_flow.DigitalesRegisterApi", FakeApi
    ), patch(
        "custom_components.digitales_register.config_flow.async_create_clientsession", lambda *a, **k: None
    ), patch(
        "custom_components.digitales_register.async_create_clientsession", lambda *a, **k: None
    ):
        yield FakeApi


def entry_data(**options):
    from custom_components.digitales_register.const import CONF_CHILD_NAME, CONF_STUDENT_ID

    data = {
        "base_url": "https://meineschule.digitalesregister.it/v2",
        "username": "eltern.kind",
        "password": "secret",
    }
    opts = {CONF_CHILD_NAME: "Kind", CONF_STUDENT_ID: "4000", **options}
    return data, opts


@pytest.fixture
def domain():
    return DOMAIN
