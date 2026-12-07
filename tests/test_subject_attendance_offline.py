"""Offline tests for per-subject attendance (gateway API).

The network part (Lessons/Subjects lookups) is replaced with a fixed
lesson -> subject map, so these pin the counting, filtering and the
"what counts as present" contract.
"""

from librus_apix import attendance
from librus_apix.attendance import (
    PRESENT_SYMBOLS,
    get_attendance_frequency,
    get_subject_attendance,
    get_subject_frequency,
)


class _FakeResponse:
    def __init__(self, payload: dict):
        self._payload = payload

    def json(self) -> dict:
        return self._payload


class _FakeToken:
    oauth = "fake-oauth"


class _FakeClient:
    GATEWAY_API_ATTENDANCE = "http://fixture/gateway/Attendances"

    def __init__(self, payload: dict):
        self.token = _FakeToken()
        self.cookies: dict = {}
        self._payload = payload

    def refresh_oauth(self) -> str:
        return "fake-oauth"

    def get(self, *_args, **_kwargs) -> _FakeResponse:
        return _FakeResponse(self._payload)


def _record(type_id: int, lesson_id: int, semester: int = 1, date: str = "2026-10-01"):
    return {
        "Type": {"Id": type_id, "Url": f"…/Types/{type_id}"},
        "Lesson": {"Id": lesson_id},
        "LessonNo": 1,
        "Semester": semester,
        "Date": date,
    }


LESSON_SUBJECTS = {10: "Matematyka", 20: "Chemia"}


def _patch_lookup(monkeypatch):
    async def fake_resolve(_client, lesson_ids):
        return {lid: LESSON_SUBJECTS[lid] for lid in lesson_ids}

    monkeypatch.setattr(attendance, "_resolve_lesson_subjects", fake_resolve)


def test_counts_symbols_per_subject(monkeypatch):
    _patch_lookup(monkeypatch)
    payload = {
        "Attendances": [
            _record(100, 10),
            _record(100, 10),
            _record(1, 10),
            _record(3, 20),
            _record(2, 20),
        ]
    }
    result = get_subject_attendance(_FakeClient(payload))
    assert result == {"Matematyka": {"ob": 2, "nb": 1}, "Chemia": {"u": 1, "sp": 1}}


def test_semester_filter(monkeypatch):
    _patch_lookup(monkeypatch)
    payload = {
        "Attendances": [
            _record(100, 10, semester=1),
            _record(1, 10, semester=2),
            _record(1, 20, semester=2),
        ]
    }
    assert get_subject_attendance(_FakeClient(payload), semester=1) == {
        "Matematyka": {"ob": 1}
    }
    assert get_subject_attendance(_FakeClient(payload), semester=2) == {
        "Matematyka": {"nb": 1},
        "Chemia": {"nb": 1},
    }


def test_date_filter(monkeypatch):
    _patch_lookup(monkeypatch)
    from datetime import datetime

    payload = {
        "Attendances": [
            _record(100, 10, date="2026-09-30"),
            _record(1, 10, date="2026-10-02"),
        ]
    }
    result = get_subject_attendance(
        _FakeClient(payload), start=datetime(2026, 10, 1)
    )
    assert result == {"Matematyka": {"nb": 1}}


def test_present_symbols_contract():
    assert PRESENT_SYMBOLS == frozenset({"ob", "sp", "wy", "k", "sz"})


def test_subject_frequency_counts_trip_contest_training_as_present():
    counts = {"Matematyka": {"wy": 1, "k": 1, "sz": 1, "nb": 1}}
    assert get_subject_frequency(None, attendances=counts) == {"Matematyka": 75.0}


def test_subject_frequency_excused_and_released_are_absent():
    counts = {"Chemia": {"ob": 1, "u": 1, "zw": 1, "nb": 1}}
    assert get_subject_frequency(None, attendances=counts) == {"Chemia": 25.0}


def test_overall_frequency_counts_contest_and_training_as_present():
    payload = {
        "Attendances": [
            {"Type": {"Id": 2022, "Url": ""}, "LessonNo": 1, "Semester": 1},
            {"Type": {"Id": 2829, "Url": ""}, "LessonNo": 2, "Semester": 1},
        ]
    }
    first, _second, _overall = get_attendance_frequency(_FakeClient(payload))
    assert first == 1.0
