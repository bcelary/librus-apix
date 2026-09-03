"""Offline test pinning the get_attendance_frequency contract.

It returns a ratio in the range 0..1 (NOT a percentage). Downstream callers
must multiply by 100 themselves. This test exists so that "fixing" it to
return percentages can't happen silently.
"""

from librus_apix.attendance import get_attendance_frequency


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


def _attendances(*entries: tuple[int, int, int]) -> dict:
    # entries: (type_id, lesson_no, semester)
    return {
        "Attendances": [
            {
                "Type": {"Id": type_id, "Url": f"…/Types/{type_id}"},
                "LessonNo": lesson_no,
                "Semester": semester,
            }
            for type_id, lesson_no, semester in entries
        ]
    }


def test_all_present_gives_ratio_one_not_hundred():
    payload = _attendances((100, 1, 1), (100, 2, 1), (100, 3, 1))
    first, second, overall = get_attendance_frequency(_FakeClient(payload))
    assert (first, overall) == (1.0, 1.0)
    assert second == 1  # empty semester falls back to 1
    assert overall <= 1.0  # ratio, never a percentage


def test_half_absent_first_semester():
    payload = _attendances((100, 1, 1), (1, 2, 1))  # 1 present, 1 absent (nb)
    first, _second, overall = get_attendance_frequency(_FakeClient(payload))
    assert first == 0.5
    assert overall == 0.5
