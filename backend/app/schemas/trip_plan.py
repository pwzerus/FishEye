from __future__ import annotations

from datetime import date

from pydantic import BaseModel, Field


class TripPlanRequest(BaseModel):
    place: str = Field(min_length=2, max_length=80)
    day: date
    fish: str | None = Field(default=None, max_length=60)  # a guide's common name
    options: list[str] = Field(default_factory=list, max_length=3)
    lang: str | None = None


class TripPlanFactOut(BaseModel):
    id: str
    source: str
    url: str | None = None


class TripPlanSectionOut(BaseModel):
    key: str  # where | when | gear | rules | safety | missing
    items: list[str]  # text with [F#] tags (none in "missing")


class TripPlanAllowanceOut(BaseModel):
    signed_in: bool
    limit: int | None = None
    remaining: int | None = None
    plus: bool = False


class TripPlanNearbyOut(BaseModel):
    name: str
    km: float
    basis: str  # agency (an agency lists an access site) | open (public land)
    agency: str | None = None
    agency_zh: str | None = None


class TripPlanResponse(BaseModel):
    # place_not_found | state_not_open | no_water, with no plan
    refusal: str | None = None
    place_label: str | None = None
    why: str | None = None  # the AI paragraph, with [F#] tags; None if it couldn't be had
    sections: list[TripPlanSectionOut] = []
    facts: list[TripPlanFactOut] = []
    # With no_water: public water nearby with no fish on record.
    nearby: list[TripPlanNearbyOut] = []
    allowance: TripPlanAllowanceOut
