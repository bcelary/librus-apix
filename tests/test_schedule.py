"""Offline tests for librus_apix.schedule.get_schedule.

These parse a committed, anonymised fixture (tests/fixtures/schedule.html) so
they need neither the mock server nor a live token. They pin the post-2026
Librus "terminarz" markup: event details in the <td> text, no title= attr.
"""

from pathlib import Path

from librus_apix.schedule import Event, get_schedule

FIXTURE = (Path(__file__).parent / "fixtures" / "schedule.html").read_text()


class _FakeResponse:
    def __init__(self, text: str):
        self.text = text


class _FakeClient:
    SCHEDULE_URL = "http://fixture/terminarz"

    def __init__(self, html: str):
        self._html = html

    def post(self, *_args, **_kwargs) -> _FakeResponse:
        return _FakeResponse(self._html)


def _schedule(include_empty: bool = False):
    return get_schedule(_FakeClient(FIXTURE), "9", "2026", include_empty)


def test_returns_events_keyed_by_day():
    schedule = _schedule()
    assert set(schedule) == {2, 5}
    assert len(schedule[2]) == 2
    assert len(schedule[5]) == 1


def test_include_empty_keeps_days_with_no_events():
    schedule = _schedule(include_empty=True)
    assert schedule[10] == []
    assert set(schedule) == {2, 5, 10}


def test_category_detail_and_data_parsed_from_cell_text():
    absence = _schedule()[2][0]
    assert isinstance(absence, Event)
    assert absence.subject == "Nieobecność"  # category, colon stripped
    assert absence.title == "Nauczyciel: Kowalska Anna"  # detail
    assert absence.data == {"Nauczyciel": "Kowalska Anna"}
    assert absence.day == "2"


def test_href_extracted_from_onclick():
    assert _schedule()[2][0].href == "szczegoly_wolne/111222"
    assert _schedule()[5][0].href == "szczegoly/333444"


def test_missing_onclick_yields_empty_href():
    cancelled = _schedule()[2][1]
    assert cancelled.subject == "Odwołane zajęcia"
    assert cancelled.href == ""


def test_lesson_number_best_effort():
    exam = _schedule()[5][0]
    assert exam.subject == "Sprawdzian"
    assert exam.number == 4
    assert exam.data["Przedmiot"] == "Matematyka"


def test_number_and_hour_default_to_empty_string_when_absent():
    absence = _schedule()[2][0]
    assert absence.number == ""
    assert absence.hour == ""
