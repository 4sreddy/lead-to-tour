from datetime import date, datetime, timezone

import pytest

from app.errors import BadData
from app.mapping import map_lead

RECEIVED = datetime(2026, 12, 26, 18, 0, tzinfo=timezone.utc)


def field(payload, label):
    return next(f for f in payload["data"]["fields"] if f["label"] == label)


def test_valid_request_becomes_a_clean_lead(payload):
    field(payload, "First Name")["value"] = "  Jordan "
    field(payload, "Email")["value"] = "Jordan@Example.com"

    assert map_lead(payload, RECEIVED) == {
        "first_name": "Jordan",
        "last_name": "Example",
        "email": "jordan@example.com",
        "phone": "+12145550123",
        "community_code": "TRINITY",
        "bedrooms": 1,
        "max_rent": 1700.0,
        "move_in_date": date(2027, 2, 1),
        # 2:00 PM in Dallas is 20:00 UTC in winter.
        "tour_start": datetime(2027, 1, 11, 20, 0, tzinfo=timezone.utc),
    }


def test_summer_tour_uses_daylight_saving_time(payload):
    field(payload, "Tour Date")["value"] = "2027-07-12"

    lead = map_lead(payload, RECEIVED)

    assert lead["tour_start"] == datetime(2027, 7, 12, 19, 0, tzinfo=timezone.utc)


def test_label_capitals_and_spaces_do_not_matter(payload):
    field(payload, "Tour Date")["label"] = " tour  DATE "

    assert map_lead(payload, RECEIVED)["first_name"] == "Jordan"


def test_optional_answers_can_be_empty(payload):
    field(payload, "Phone Number")["value"] = None
    field(payload, "Maximum Monthly Rent")["value"] = None

    lead = map_lead(payload, RECEIVED)

    assert lead["phone"] is None
    assert lead["max_rent"] is None


@pytest.mark.parametrize(
    ("label", "value", "problem"),
    [
        ("Email", "not-an-email", "Missing or invalid: email"),
        ("First Name", "   ", "Missing or invalid: first_name"),
        ("Bedrooms", -1, "Missing or invalid: bedrooms"),
        ("Tour Time", [], "Missing or invalid: tour_time"),
        ("Tour Date", "2026-12-01", "Tour is in the past"),
        ("Move-in Date", "2026-12-18", "Move-in date is in the past"),
    ],
)
def test_bad_answers_are_explained(payload, label, value, problem):
    field(payload, label)["value"] = value

    with pytest.raises(BadData) as error:
        map_lead(payload, RECEIVED)

    assert str(error.value) == problem


def test_unknown_community_is_explained(payload):
    field(payload, "Community")["options"][0]["text"] = "Somewhere Else"

    with pytest.raises(BadData, match="Community is not one we know"):
        map_lead(payload, RECEIVED)
