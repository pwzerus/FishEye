"""Trip plans (services/trip_plan.py): public water near a place, with fish on
record, the day's weather, gear, rules and safety, all from FishEye's own
reviewed text. Plus accounts also get the AI's "why these picks" paragraph.

An account is needed: plans are counted per day (services/trip_quota.py).
Nothing is taken from the day's allowance when no plan can be written (the
place isn't found, isn't in an open state, or has no water to suggest), and
an AI paragraph that fails or doesn't pass its check just leaves the plan
without it.
"""
from __future__ import annotations

import logging
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api import rate_limits
from app.api.auth_deps import optional_user, require_user, same_origin
from app.api.deps import get_db
from app.knowledge.species_guides import get_guide
from app.models.community import User
from app.schemas.trip_plan import (
    TripPlanAllowanceOut,
    TripPlanFactOut,
    TripPlanNearbyOut,
    TripPlanRequest,
    TripPlanResponse,
    TripPlanSectionOut,
)
from app.services import ai_budget, trip_quota
from app.services import trip_plan as tp
from app.services.ai_quota import today
from app.services.llm import get_provider
from app.services.llm.base import LLMUnavailable

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/trip-plan", tags=["trip-plan"])

USED_TODAY = "You've used today's free plan. Come back tomorrow."
# How far ahead a plan may be asked for; NWS forecasts only the first 7 days.
MAX_DAYS_AHEAD = 30


def _allowance(db: Session, user: User | None) -> TripPlanAllowanceOut:
    if user is None:
        return TripPlanAllowanceOut(signed_in=False)
    a = trip_quota.allowance(db, user)
    return TripPlanAllowanceOut(signed_in=True, limit=a.limit, remaining=a.remaining, plus=a.plus)


@router.get("/allowance", response_model=TripPlanAllowanceOut)
def allowance(db: Session = Depends(get_db), user: User | None = Depends(optional_user)) -> TripPlanAllowanceOut:
    return _allowance(db, user)


@router.post("", response_model=TripPlanResponse,
             dependencies=[Depends(same_origin), Depends(require_user), Depends(rate_limits.LLM)])
def make_plan(payload: TripPlanRequest, db: Session = Depends(get_db),
              user: User = Depends(require_user)) -> TripPlanResponse:
    first = today()
    if not first - timedelta(days=1) <= payload.day <= first + timedelta(days=MAX_DAYS_AHEAD):
        raise HTTPException(status_code=422, detail=f"Pick a day from today to {MAX_DAYS_AHEAD} days ahead.")
    options = frozenset(o for o in payload.options if o in tp.OPTIONS)
    guide = get_guide(payload.fish) if payload.fish else None
    lang = "zh" if payload.lang == "zh" else "en"
    req = tp.TripRequest(place=payload.place.strip(), day=payload.day, options=options,
                         fish=guide.common_name if guide else None, lang=lang)

    b = tp.gather(db, req)
    if b.refusal:
        return TripPlanResponse(refusal=b.refusal, place_label=b.place_label,
                                nearby=[TripPlanNearbyOut(**n) for n in b.nearby], allowance=_allowance(db, user))
    if not trip_quota.reserve(db, user):
        raise HTTPException(status_code=429, detail=USED_TODAY)

    why = None
    if trip_quota.gets_ai(user) and ai_budget.available() and not ai_budget.exhausted(db):
        try:
            why, _ = tp.write_why(b, get_provider())
        except LLMUnavailable as exc:
            logger.warning("trip plan: no AI paragraph (%s)", exc)

    used = {fid for _, items in tp.plan_blocks(b, lang, why) for item in items for fid in tp._TAG.findall(item)}
    return TripPlanResponse(
        place_label=b.place_label,
        why=why,
        sections=[TripPlanSectionOut(key=k, items=items) for k, items in tp.plan_blocks(b, lang)],
        facts=[TripPlanFactOut(id=f.id, source=f.source, url=f.url) for f in b.facts if f.id in used],
        allowance=_allowance(db, user),
    )
