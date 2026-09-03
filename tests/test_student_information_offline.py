"""Offline test for the "lucky number not enabled" case.

Many schools do not pay for the Szczęśliwy Numerek feature; Librus then
renders ``<span class="luckyNumber"><b>?</b></span>``. get_student_information
must return "?" for that, not raise.
"""

from pathlib import Path

from librus_apix.student_information import get_student_information

FIXTURE = (Path(__file__).parent / "fixtures" / "student_info.html").read_text()


class _FakeResponse:
    def __init__(self, text: str):
        self.text = text


class _FakeClient:
    INFO_URL = "http://fixture/informacja"

    def get(self, *_args, **_kwargs) -> _FakeResponse:
        return _FakeResponse(FIXTURE)


def test_unset_lucky_number_is_question_mark():
    info = get_student_information(_FakeClient())
    assert info.lucky_number == "?"
    assert info.name == "Jan Kowalski"
    assert info.number == 7
    assert info.class_name == "3 A LO"
