"""The made-up communities, and what each one means to the other systems."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Community:
    code: str
    name: str
    cbsa_code: str
    timezone: str


COMMUNITIES = {
    community.code: community
    for community in [
        Community("TRINITY", "Trinity Uptown (Dallas)", "19100", "America/Chicago"),
        Community("CEDAR", "Cedar Row (Austin)", "12420", "America/Chicago"),
    ]
}
