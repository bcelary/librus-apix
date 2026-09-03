"""
This module provides functions for retrieving schedule information from the Librus site, parsing it, and formatting it into a structured representation.

Classes:
    - Event: Represents an event in the schedule with various attributes like title, subject, day, etc.

Functions:
    - schedule_detail: Fetches detailed schedule information for a specific prefix and detail URL suffix.
    - get_schedule: Fetches the schedule for a specific month and year.

Usage:
    ```python
    from librus_apix.client import new_client

    # Create a new client instance
    client = new_client()
    client.get_token(username, password)


    # Fetch the schedule for a specific month and year
    month = "01"
    year = "2024"
    include_empty = True
    monthly_schedule = get_schedule(client, month, year, include_empty)

    # Fetch detailed schedule information
    day_one = monthly_schedule[1].href
    prefix, suffix = day_one.split("/")
    detailed_schedule = schedule_detail(client, prefix, detail_url)
    ```
"""

import re
from collections import defaultdict
from dataclasses import dataclass
from typing import DefaultDict, Dict, List, Union

from bs4 import BeautifulSoup, NavigableString, Tag

from librus_apix.client import Client
from librus_apix.exceptions import ParseError
from librus_apix.helpers import no_access_check


@dataclass
class Event:
    """
    Represents an event in the schedule (Librus "terminarz").

    The terminarz only ever carries *events* — teacher absences, cancelled
    lessons, tests, trips, school-wide notices — never regular timetable
    lessons. Since a 2026 Librus markup change the event details live in the
    cell text (``Category:<br/>key: value`` lines), not a ``title=`` attribute.

    Attributes:
        title (str): The event detail — the cell text lines after the first,
            joined with a space (e.g. "Nauczyciel: Kowalska Anna").
        subject (str): The event *category*, taken from the first cell line with
            any trailing colon stripped (e.g. "Nieobecność", "Odwołane
            zajęcia", "Sprawdzian"). It is the event type, not a school subject.
        data (dict): "key: value" pairs parsed from the remaining cell lines.
        day (str): The day of the month on which the event occurs.
        number (Union[int, str]): Lesson number if the event names one, else "".
        hour (str): "HH:MM" start time if the event names one, else "".
        href (str): 'prefix'/'suffix' joined with a slash (this should be reworked...).
    """

    title: str
    subject: str
    data: dict
    day: str
    number: Union[int, str]
    hour: str
    href: str


def schedule_detail(client: Client, prefix: str, detail_url: str) -> Dict[str, str]:
    """
    Fetches the detailed schedule information for a specific prefix and detail URL suffix.

    Args:
        client (Client): The client object for making HTTP requests.
        prefix (str): The prefix of the schedule URL.
        detail_url (str): The detail URL of the schedule.

    Returns:
        Dict[str, str]: A dictionary containing schedule details.
    """
    schedule = {}
    div = no_access_check(
        BeautifulSoup(
            client.get(client.SCHEDULE_URL + prefix + "/" + detail_url).text, "lxml"
        )
    ).find("div", attrs={"class": "container-background"})

    if div is None or isinstance(div, NavigableString):
        raise ParseError("Error in parsing schedule details.")
    tr: List[Tag] = div.find_all("tr", attrs={"class": ["line0", "line1"]})
    for s in tr:
        th = s.find("th")
        td = s.find("td")
        if td is None or th is None:
            continue
        schedule[th.text.strip()] = td.text.strip()
    return schedule


def _cell_lines(td: Tag) -> List[str]:
    """Return the cell's text as a list of non-empty lines, splitting on <br>."""
    for br in td.find_all("br"):
        br.replace_with("\n")
    text = td.get_text().replace("\xa0", " ")
    return [line.strip() for line in text.split("\n") if line.strip()]


def _parse_event_cell(lines: List[str]) -> tuple[str, str, Dict[str, str]]:
    """Split a schedule cell's text lines into (category, detail, data).

    category -- first line, trailing ':' stripped ("Nieobecność", "Sprawdzian").
    detail   -- remaining lines joined with a space.
    data     -- {key: value} for remaining lines shaped "Key: value".
    """
    if not lines:
        return "", "", {}
    category = lines[0].rstrip(":").strip()
    rest = lines[1:]
    detail = " ".join(rest)
    data: Dict[str, str] = {}
    for line in rest:
        if ":" in line:
            key, val = line.split(":", 1)
            key, val = key.strip(), val.strip()
            if key and val:
                data[key] = val
    return category, detail, data


_NUMBER_RE = re.compile(r"(?:nr lekcji|godzina lekcyjna|lekcj[ai] nr)\s*:?\s*(\d+)", re.I)
_HOUR_RE = re.compile(r"\b([0-2]?\d:[0-5]\d)\b")


def _event_href(td: Tag) -> str:
    """Extract 'prefix/suffix' from the cell's onclick=location.href='...'."""
    onclick = td.attrs.get("onclick", "")
    if "'" not in onclick:
        return ""
    parts = onclick.split("'")
    if len(parts) < 2:
        return ""
    path = parts[1].strip("/").split("/")  # ['terminarz', 'szczegoly_wolne', '123']
    return "/".join(path[1:]) if len(path) >= 2 else ""


def get_schedule(
    client: Client, month: str, year: str, include_empty: bool = False
) -> DefaultDict[int, List[Event]]:
    """
    Fetches the schedule for a specific month and year.

    Args:
        client (Client): The client object for making HTTP requests.
        month (str): The month for which the schedule is requested.
        year (str): The year for which the schedule is requested.
        include_empty (bool, optional): Flag to include empty schedules. Defaults to False.

    Returns:
        DefaultDict[int, List[Event]]: A dictionary containing the schedule for each day of the month.
    """
    schedule = defaultdict(list)
    soup = no_access_check(
        BeautifulSoup(
            client.post(client.SCHEDULE_URL, data={"rok": year, "miesiac": month}).text,
            "lxml",
        )
    )
    days = soup.find_all("div", attrs={"class": "kalendarz-dzien"})
    if len(days) < 1:
        raise ParseError("Error in parsing days of the schedule.")
    for day in days:
        number_div = day.find("div", attrs={"class": "kalendarz-numer-dnia"})
        try:
            d = int(number_div.text)
        except (AttributeError, ValueError):
            raise ParseError("Error while parsing day number")
        if include_empty is True:
            schedule[d] = []
        for row in day.find_all("tr"):
            td = row.find("td")
            if td is None or isinstance(td, NavigableString):
                continue
            lines = _cell_lines(td)
            if not lines:
                continue
            category, detail, data = _parse_event_cell(lines)
            joined = " ".join(lines)
            number_match = _NUMBER_RE.search(joined)
            number: Union[int, str] = int(number_match.group(1)) if number_match else ""
            hour_match = _HOUR_RE.search(joined)
            hour = hour_match.group(1) if hour_match else ""
            schedule[d].append(
                Event(detail, category, data, str(d), number, hour, _event_href(td))
            )
    return schedule


@dataclass
class RecentEvent:
    """
    The events inside recent_schedule differ a little bit
    the .data should contain event name, date from to and duration
    I might be able to extract into separate values if I get html
    """

    date_added: str
    type: str
    data: str


def _sanitize_data(data: str) -> str:
    return (
        data.replace("&nbsp;", " ")
        .replace("<br/>", "<br>")
        .replace("<br>", "\n")
        .strip()
    )


def get_recently_added_schedule(client: Client) -> List[RecentEvent]:
    """
    Events can be viewed only once here, any subsequent call won't have same events
    Made blindly based on a screenshot, still untested...
    """
    events = []
    soup = no_access_check(
        BeautifulSoup(
            client.get(client.RECENT_SCHEDULE_URL).text,
            "lxml",
        )
    )
    bg = soup.select_one("div.container-background")
    if bg is None:
        raise ParseError("Unable to locate recent schedule container-background")
    table = soup.select_one("table")
    if table is None:
        return []
    rows = table.select("tr")
    for row in rows:
        tds = row.select("td")
        if len(tds) != 4:
            continue
        _, date_added, _type, data = tds
        data = _sanitize_data(data.text)
        # unsure about that so we'll check
        if "czas dodania" in date_added and "rodzaj zdarzenia" in _type:
            continue
        event = RecentEvent(date_added.text.strip(), _type.text.strip(), data)
        events.append(event)
    return events
