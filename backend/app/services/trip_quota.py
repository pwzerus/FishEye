"""How many trip plans an account may make in a UTC day (api/trip_plan.py).

Free accounts: `trip_plans_per_day` (one), FishEye's own text only. Plus and
admins: no limit, and the AI's "why these picks" paragraph while the month's
AI budget lasts (the product owner, 2026-12-18).
 Counted per email address as a one-way key, like the AI answers
(services/ai_quota.py), so a deleted and remade account gets nothing back.

A plan is reserved only once one can be written (the place was found and has
water), with the same single conditional UPDATE as ai_quota.reserve, so two
requests at once can't both take the last one.
"""
from __future__ import annotations

from datetime import date, timedelta

from sqlalchemy import delete, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.community import TripPlanUsage, User
from app.services.ai_quota import KEEP_DAYS, Allowance, email_key, today


def gets_ai(user: User) -> bool:
    return bool(user.is_plus or user.is_admin)


def _limit_for(user: User) -> int | None:
    return None if user.is_admin or user.is_plus else get_settings().trip_plans_per_day


def allowance(db: Session, user: User, day: date | None = None) -> Allowance:
    day = day or today()
    used = db.scalar(select(TripPlanUsage.used).where(TripPlanUsage.email_key == email_key(user.email),
                                                      TripPlanUsage.day == day)) or 0
    return Allowance(_limit_for(user), used, plus=bool(user.is_plus))


def reserve(db: Session, user: User, day: date | None = None) -> bool:
    """Take one plan from today's allowance. False if none are left."""
    day = day or today()
    key = email_key(user.email)
    db.execute(delete(TripPlanUsage).where(TripPlanUsage.day < day - timedelta(days=KEEP_DAYS)))
    if not db.scalar(select(TripPlanUsage.id).where(TripPlanUsage.email_key == key, TripPlanUsage.day == day)):
        try:
            with db.begin_nested():
                db.add(TripPlanUsage(email_key=key, day=day, used=0))
        except IntegrityError:
            pass  # another request made it first
    stmt = update(TripPlanUsage).where(TripPlanUsage.email_key == key, TripPlanUsage.day == day)
    limit = _limit_for(user)
    if limit is not None:
        stmt = stmt.where(TripPlanUsage.used < limit)
    taken = db.execute(stmt.values(used=TripPlanUsage.used + 1)).rowcount == 1
    db.commit()
    return taken
