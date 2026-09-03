"""Offline test: a school-disabled completed-lessons view is reported as such.

Without this, get_completed just returns [] for a disabled view, which a
caller cannot tell apart from "no lessons in range".
"""

from pathlib import Path

import pytest

from librus_apix.completed_lessons import get_completed, get_max_page_number
from librus_apix.exceptions import ViewDisabledError

FIXTURE = (
    Path(__file__).parent / "fixtures" / "completed_lessons_disabled.html"
).read_text()


class _FakeResponse:
    def __init__(self, text: str):
        self.text = text


class _FakeClient:
    COMPLETED_LESSONS_URL = "http://fixture/zrealizowane_lekcje"

    def post(self, *_args, **_kwargs) -> _FakeResponse:
        return _FakeResponse(FIXTURE)


def test_get_completed_raises_on_disabled_view():
    with pytest.raises(ViewDisabledError):
        get_completed(_FakeClient(), "2026-09-01", "2026-09-03")


def test_get_max_page_number_raises_on_disabled_view():
    with pytest.raises(ViewDisabledError):
        get_max_page_number(_FakeClient(), "2026-09-01", "2026-09-03")
