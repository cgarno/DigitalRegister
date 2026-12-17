"""Pure parser tests (no Home Assistant instance needed)."""
import pytest

from custom_components.digitales_register.parsers import (
    _extract_calendar_lessons,
    _quill_to_text,
    _schedule_changes,
    absence_groups,
    child_name_from_profile,
    has_lessons_on,
    normalize_base_url,
    subject_has_detail,
    subject_signature,
)

from .conftest import ABSENCES, CALENDAR

URL = "https://meineschule.digitalesregister.it/v2"


@pytest.mark.parametrize(
    "text",
    [
        "meineschule",
        " Meineschule ",
        "meineschule.digitalesregister.it",
        "https://meineschule.digitalesregister.it",
        "https://meineschule.digitalesregister.it/",
        "https://meineschule.digitalesregister.it/v2",
        "https://meineschule.digitalesregister.it/v2/",
        "https://meineschule.digitalesregister.it/v2/#student/dashboard",
        "http://meineschule.digitalesregister.it/v2/login",
        "meineschule.digitalesregister.it/v2?x=1",
    ],
)
def test_normalize_base_url(text):
    assert normalize_base_url(text) == URL


def test_normalize_base_url_empty():
    with pytest.raises(ValueError):
        normalize_base_url("  ")


def test_child_name_from_profile():
    assert child_name_from_profile({"name": "Eltern-Account 1 Muster Kind Maria"}) == "Kind Maria"
    assert child_name_from_profile({"name": "Eltern-Account 2 Muster Kind"}) == "Kind"
    assert child_name_from_profile({"name": "Max Muster"}) == ""
    assert child_name_from_profile({}) == ""


def test_absence_groups():
    groups = absence_groups(ABSENCES)
    assert len(groups) == 1
    assert groups[0]["lessons"] == 2
    assert groups[0]["minutes"] == 100
    assert groups[0]["status"] == "entschuldigt"


def test_lessons_and_quiet_days():
    lessons = _extract_calendar_lessons(CALENDAR)
    assert [l["date"] for l in lessons] == ["2026-12-07", "2026-12-08"]
    assert has_lessons_on(lessons, "2026-12-07")
    assert not has_lessons_on(lessons, "2026-12-12")  # Saturday


def test_pause_is_not_a_lesson():
    lessons = [{"date": "2026-12-07", "subject": {"name": "Pause"}}]
    assert not has_lessons_on(lessons, "2026-12-07")


def test_subject_signature_changes_with_grades():
    row = {"subjectId": 2, "grades": [], "countObservations": 0}
    before = subject_signature(row)
    assert not subject_has_detail(row)
    row["grades"].append({"id": 1})
    assert subject_signature(row) != before
    assert subject_has_detail(row)


def test_schedule_changes():
    old = {"d|1": {"date": "2026-12-07", "subject": "MAT", "teachers": ["A"], "cancelled": False, "substitute": False, "room": None}}
    new = {"d|1": {**old["d|1"], "cancelled": True}}
    changes = _schedule_changes(old, new, "2026-12-07", "2026-12-11")
    assert changes[0]["change"] == "cancelled"


def test_quill():
    assert _quill_to_text('{"ops":[{"insert":"Hallo "},{"insert":"Welt"}]}') == "Hallo Welt"
    assert _quill_to_text("plain") == "plain"


def test_student_id_from_subjects_page():
    from custom_components.digitales_register.api import student_id_from_subjects_page

    assert student_id_from_subjects_page("<div ng-init='init(12345)'>") == "12345"
    assert student_id_from_subjects_page('<div ng-init="init( \'12345\' )">') == "12345"
    assert student_id_from_subjects_page("<div>nichts</div>") == ""
