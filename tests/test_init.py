"""Setup, entities, polling cache, events, services, diagnostics."""
from datetime import timedelta

import pytest
from freezegun.api import FrozenDateTimeFactory
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_capture_events

from custom_components.digitales_register.const import DOMAIN, EVENT_GRADE
from custom_components.digitales_register.diagnostics import async_get_config_entry_diagnostics

from .conftest import entry_data


@pytest.fixture
async def setup(hass: HomeAssistant, fake_api, freezer: FrozenDateTimeFactory):
    await hass.config.async_set_time_zone("Europe/Rome")
    freezer.move_to("2026-12-07 09:00:00+01:00")
    data, options = entry_data()
    entry = MockConfigEntry(domain=DOMAIN, data=data, options=options, version=4, title="Digitales Register – Kind", unique_id="acc")
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


def _state(hass, entry, key, platform="sensor"):
    reg = er.async_get(hass)
    entity_id = reg.async_get_entity_id(platform, DOMAIN, f"{entry.entry_id}_{key}")
    assert entity_id, key
    return hass.states.get(entity_id)


async def test_sensors(hass, setup):
    entry = setup
    assert _state(hass, entry, "semester_average").state == "8.0"
    assert _state(hass, entry, "semester_average").attributes["state_class"] == "measurement"
    assert _state(hass, entry, "absences").state == "3"
    assert _state(hass, entry, "absence_percentage").state == "1.5"
    assert _state(hass, entry, "next_exam_date").state == "2026-12-09"
    assert _state(hass, entry, "next_homework").state == "Seite 12 lesen"
    assert _state(hass, entry, "grades_total").state == "1"
    assert _state(hass, entry, "messages_unread").state == "0"
    # German names via translation keys (entity_id from the device name)
    assert _state(hass, entry, "next_exam").entity_id == "sensor.digitales_register_kind_next_exam"


async def test_subject_sensor_disabled_by_default(hass, setup):
    reg = er.async_get(hass)
    entity_id = reg.async_get_entity_id("sensor", DOMAIN, f"{setup.entry_id}_subject_2_average")
    assert entity_id
    assert reg.async_get(entity_id).disabled_by is er.RegistryEntryDisabler.INTEGRATION


async def test_calendars_and_events_exist(hass, setup):
    for key in ("school_calendar", "tasks_calendar", "exams_calendar", "absence_calendar"):
        assert _state(hass, setup, key, "calendar") is not None
    for key in ("grade_event", "schedule_change_event", "message_event"):
        assert _state(hass, setup, key, "event") is not None


async def test_subject_details_are_cached(hass, setup):
    coordinator = setup.runtime_data
    api = coordinator.api
    assert api.detail_calls == [2]  # only the subject with grades
    await coordinator.async_refresh()
    assert api.detail_calls == [2]  # unchanged overview: from cache
    api.subjects["subjects"][0]["grades"].append({"id": 901, "grade": "9", "date": "2026-12-07"})
    await coordinator.async_refresh()
    assert api.detail_calls == [2, 2]


async def test_new_grade_fires_bus_event_and_entity(hass, setup):
    coordinator = setup.runtime_data
    api = coordinator.api
    events = async_capture_events(hass, EVENT_GRADE)
    api.subjects["subjects"][0]["grades"].append({"id": 901, "grade": "9", "date": "2026-12-07"})
    api.details[2]["grades"].append({"id": 901, "grade": "9", "date": "2026-12-07", "name": "Test 2"})
    await coordinator.async_refresh()
    await hass.async_block_till_done()
    assert len(events) == 1
    assert events[0].data["actual_value"] == "9"
    state = _state(hass, setup, "grade_event", "event")
    assert state.attributes["event_type"] == "new"
    assert state.attributes["actual_value"] == "9"
    assert "raw" not in state.attributes


async def test_quiet_interval_on_weekend(hass, fake_api, freezer):
    await hass.config.async_set_time_zone("Europe/Rome")
    freezer.move_to("2026-12-12 11:00:00+01:00")  # Saturday, no lessons
    data, options = entry_data()
    entry = MockConfigEntry(domain=DOMAIN, data=data, options=options, version=4)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    coordinator = entry.runtime_data
    assert coordinator.quiet_reason == "kein_unterricht"
    assert coordinator.update_interval == timedelta(minutes=60)


async def test_school_day_interval(hass, setup):
    coordinator = setup.runtime_data
    assert coordinator.quiet_reason is None
    assert coordinator.update_interval == timedelta(minutes=10)


async def test_mark_message_read_old_and_new_field(hass, setup):
    api = setup.runtime_data.api
    await hass.services.async_call(DOMAIN, "mark_message_read", {"entry_id": setup.entry_id, "message_id": "11"}, blocking=True)
    await hass.services.async_call(DOMAIN, "mark_message_read", {"config_entry_id": setup.entry_id, "message_id": 12}, blocking=True)
    assert api.marked == [11, 12]


async def test_refresh_service(hass, setup):
    api = setup.runtime_data.api
    await hass.services.async_call(DOMAIN, "refresh", {}, blocking=True)
    assert api.detail_calls == [2, 2]  # forced re-fetch


async def test_diagnostics_redacts_names(hass, setup):
    diag = await async_get_config_entry_diagnostics(hass, setup)
    text = str(diag)
    assert "secret" not in text
    assert "eltern.kind" not in text
    assert "Muster" not in text
    assert "Lehrerin" not in text
    assert diag["entry"]["options"]["child_name"] == "**REDACTED**"


async def test_diagnostics_redacts_raw_api_fields(hass, setup):
    api = setup.runtime_data.api
    api.dashboard[0]["items"][0]["subtitle"] = "SECRET-SUBTITLE"
    api.subjects["subjects"][0]["student"] = {"id": "98765", "firstName": "X", "lastName": "Y"}
    api.details[2]["grades"][0].update(
        {"studentId": 98765, "teacherId": 4567, "created": "Von SECRET-TEACHER am 01.12.2026 eingetragen",
         "description": "SECRET-DESC"}
    )
    api.notifications = [
        {"id": 77, "fromUserId": 11111, "toUserId": 22222, "userId": 33333, "type": "observation",
         "objectId": 5, "title": "Neue Beobachtung · MUS · SECRET-TITLE", "subTitle": "SECRET-SUBTITLE2"}
    ]
    api.absences["absences"][0].update({"reason_signature": "SECRET-SIG", "selfdecl_input": "SECRET-SELF"})
    await hass.services.async_call(DOMAIN, "refresh", {}, blocking=True)
    await hass.async_block_till_done()

    text = str(await async_get_config_entry_diagnostics(hass, setup))
    for secret in ("SECRET", "98765", "4567", "11111", "22222", "33333", "meineschule"):
        assert secret not in text, secret


async def test_unload(hass, setup):
    assert await hass.config_entries.async_unload(setup.entry_id)
    await hass.async_block_till_done()
    # services stay registered (registered in async_setup)
    assert hass.services.has_service(DOMAIN, "refresh")
