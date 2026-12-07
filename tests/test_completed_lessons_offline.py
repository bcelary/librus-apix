"""Offline test: a school-disabled completed-lessons view is reported as such.

Without this, get_completed just returns [] for a disabled view, which a
caller cannot tell apart from "no lessons in range".
"""

from pathlib import Path

import pytest

from librus_apix.completed_lessons import (
    get_completed,
    get_max_page_number,
    is_view_restricted,
)
from librus_apix.exceptions import ViewDisabledError

FIXTURES = Path(__file__).parent / "fixtures"
FIXTURE = (FIXTURES / "completed_lessons_disabled.html").read_text()
RESTRICTED = (FIXTURES / "completed_lessons_restricted.html").read_text()


class _FakeResponse:
    def __init__(self, text: str):
        self.text = text


class _FakeClient:
    COMPLETED_LESSONS_URL = "http://fixture/zrealizowane_lekcje"

    def __init__(self, html: str = FIXTURE):
        self._html = html

    def post(self, *_args, **_kwargs) -> _FakeResponse:
        return _FakeResponse(self._html)


def test_get_completed_raises_on_disabled_view():
    with pytest.raises(ViewDisabledError):
        get_completed(_FakeClient(), "2026-09-01", "2026-09-03")


def test_get_max_page_number_raises_on_disabled_view():
    with pytest.raises(ViewDisabledError):
        get_max_page_number(_FakeClient(), "2026-09-01", "2026-09-03")


def test_is_view_restricted_raises_on_disabled_view():
    with pytest.raises(ViewDisabledError):
        is_view_restricted(_FakeClient(), "2026-09-01", "2026-09-03")


def test_restricted_view_is_detected_and_does_not_raise():
    # The restricted notice capitalises "Administratora" and shares its
    # container with the filter form; both used to defeat the check.
    client = _FakeClient(RESTRICTED)
    assert is_view_restricted(client, "2026-11-30", "2026-12-07") is True
    assert get_completed(client, "2026-11-30", "2026-12-07") == []
    assert get_max_page_number(client, "2026-11-30", "2026-12-07") == 0
