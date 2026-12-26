"""Turn Tally's raw answers into a clean lead."""

from datetime import date, datetime, timezone
from typing import Annotated
from zoneinfo import ZoneInfo

from pydantic import BaseModel, EmailStr, Field, StringConstraints, ValidationError

from app.communities import COMMUNITIES
from app.errors import BadData

# Form label -> our field name. Capitals and extra spaces are ignored.
FIELD_MAP = {
    "first name": "first_name",
    "last name": "last_name",
    "email": "email",
    "phone": "phone",
    "phone number": "phone",
    "community": "community",
    "bedrooms": "bedrooms",
    "maximum monthly rent": "max_rent",
    "move-in date": "move_in_date",
    "tour date": "tour_date",
    "tour time": "tour_time",
}

RequiredText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class Answers(BaseModel):
    first_name: RequiredText
    last_name: RequiredText
    email: EmailStr
    phone: str | None = None
    community: RequiredText
    bedrooms: int = Field(ge=0, le=10)
    max_rent: float | None = Field(default=None, gt=0)
    move_in_date: date
    tour_date: date
    tour_time: RequiredText


def normalize(text):
    return " ".join(str(text).split()).casefold()


def read_value(field):
    """Dropdowns send option IDs, so look up the text the person actually saw."""
    value = field.get("value")
    if field.get("type") != "DROPDOWN" or not value:
        return value

    names = {option["id"]: option["text"] for option in field.get("options", [])}
    return names.get(value[0])


def read_time(text):
    for time_format in ("%I:%M %p", "%H:%M"):
        try:
            return datetime.strptime(text.strip().upper(), time_format).time()
        except ValueError:
            pass
    raise BadData("Tour time is not a valid time")


def find_community(name):
    for community in COMMUNITIES.values():
        if normalize(community.name) == normalize(name):
            return community
    raise BadData("Community is not one we know")


def map_lead(payload, received_at):
    """Return the lead's fields, or raise BadData explaining what is wrong."""
    raw = {}
    for field in payload["data"].get("fields", []):
        name = FIELD_MAP.get(normalize(field.get("label")))
        if name:
            raw[name] = read_value(field)

    try:
        answers = Answers.model_validate(raw)
    except ValidationError as error:
        # Name the fields but not the values, to keep personal data out of logs.
        fields = sorted({str(problem["loc"][0]) for problem in error.errors()})
        raise BadData(f"Missing or invalid: {', '.join(fields)}") from None

    community = find_community(answers.community)
    zone = ZoneInfo(community.timezone)
    tour_start = datetime.combine(
        answers.tour_date, read_time(answers.tour_time), tzinfo=zone
    ).astimezone(timezone.utc)

    if tour_start <= received_at:
        raise BadData("Tour is in the past")
    if answers.move_in_date < received_at.astimezone(zone).date():
        raise BadData("Move-in date is in the past")

    return {
        "first_name": answers.first_name,
        "last_name": answers.last_name,
        "email": answers.email.lower(),
        "phone": answers.phone or None,
        "community_code": community.code,
        "bedrooms": answers.bedrooms,
        "max_rent": answers.max_rent,
        "move_in_date": answers.move_in_date,
        "tour_start": tour_start,
    }
