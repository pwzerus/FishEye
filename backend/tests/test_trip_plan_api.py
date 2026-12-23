"""The trip-plan route (app/api/trip_plan.py): an account is needed, a free
account gets one plan a day without the AI paragraph, Plus gets the AI
paragraph with no limit, and a request that can't be planned uses nothing. The planner and
the model are stood in for: no database lakes, no network, no API key."""
from datetime import date, timedelta

import pytest
from sqlalchemy import select

from app.api import trip_plan as api
from app.db.types import utcnow
from app.models.community import User
from app.services import trip_plan as tp
from tests.conftest import signup

DAY = (date.today() + timedelta(days=2)).isoformat()
BODY = {"place": "48911", "day": DAY, "options": ["first_time", "kids", "nonsense"], "lang": "zh"}


def fake_bundle(refusal=None):
    b = tp.Bundle(request={"place": "48911", "day": DAY, "options": ["first_time"], "fish": None, "lang": "zh"})
    b.place_label = "Lansing, MI"
    if refusal:
        b.refusal = refusal
        if refusal == "no_water":
            b.nearby = [{"id": 7, "name": "Finger Lake", "km": 15.6, "basis": "open"}]
        return b
    b.spots = [{"name": "Lake Lansing"}]
    b.say("where", "First choice: Lake Lansing.", "**首选：Lake Lansing**。", "FishEye", "https://example.org/a")
    b.say("rules", "Anglers 17 and older need a license.", "17 岁及以上需要钓鱼执照。", "Michigan DNR", "https://example.org/b")
    b.add("A fact no line uses.", "nobody")
    b.lack("No forecast yet.", "还没有天气预报。")
    return b


@pytest.fixture
def planner(monkeypatch):
    state = {"refusal": None, "calls": 0}
    monkeypatch.setattr(api.tp, "gather", lambda db, req: fake_bundle(state["refusal"]))

    def why(b, provider):
        state["calls"] += 1
        return "Lake Lansing 离你最近[F1]。", 0.001

    monkeypatch.setattr(api.tp, "write_why", why)
    monkeypatch.setattr(api.ai_budget, "available", lambda: True)
    monkeypatch.setattr(api, "get_provider", lambda: object())
    return state


def make_plus(db_session, email):
    user = db_session.scalar(select(User).where(User.email == email))
    user.plus_until = utcnow() + timedelta(days=30)
    db_session.commit()


def test_a_plan_needs_an_account(make_client, planner):
    c = make_client()
    assert c.get("/api/trip-plan/allowance").json()["signed_in"] is False
    assert c.post("/api/trip-plan", json=BODY).status_code == 401


def test_free_account_gets_one_plan_a_day_without_the_ai_paragraph(make_client, planner):
    c = make_client()
    signup(c)
    assert c.get("/api/trip-plan/allowance").json() == {"signed_in": True, "limit": 1, "remaining": 1, "plus": False}
    body = c.post("/api/trip-plan", json=BODY).json()
    assert body["why"] is None
    assert [s["key"] for s in body["sections"]] == ["where", "rules", "missing"]
    assert body["sections"][0]["items"] == ["**首选：Lake Lansing**。[F1]"]
    assert [f["id"] for f in body["facts"]] == ["F1", "F2"]  # only the facts the plan cites
    assert body["allowance"]["remaining"] == 0
    assert planner["calls"] == 0

    again = c.post("/api/trip-plan", json=BODY)
    assert again.status_code == 429
    assert "today's free plan" in again.json()["detail"]


def test_a_place_that_cant_be_planned_uses_nothing(make_client, planner):
    c = make_client()
    signup(c)
    planner["refusal"] = "state_not_open"
    body = c.post("/api/trip-plan", json=BODY).json()
    assert body["refusal"] == "state_not_open" and body["sections"] == []
    assert body["allowance"]["remaining"] == 1
    planner["refusal"] = "no_water"
    body = c.post("/api/trip-plan", json=BODY).json()
    assert body["refusal"] == "no_water" and body["allowance"]["remaining"] == 1
    assert body["nearby"] == [{"name": "Finger Lake", "km": 15.6, "basis": "open", "agency": None, "agency_zh": None}]


def test_plus_has_no_daily_limit(make_client, planner, db_session):
    c = make_client()
    signup(c, email="plus@example.com")
    make_plus(db_session, "plus@example.com")
    for _ in range(8):  # past a free day's one; under the per-client rate limit (10 a minute)
        body = c.post("/api/trip-plan", json=BODY).json()
        assert body["why"] == "Lake Lansing 离你最近[F1]。"
    assert body["allowance"]["limit"] is None and body["allowance"]["remaining"] is None


def test_a_day_too_far_ahead_is_refused(make_client, planner):
    c = make_client()
    signup(c)
    far = (date.today() + timedelta(days=60)).isoformat()
    assert c.post("/api/trip-plan", json={**BODY, "day": far}).status_code == 422


def test_without_the_ai_budget_the_plan_still_comes(make_client, planner, monkeypatch, db_session):
    monkeypatch.setattr(api.ai_budget, "available", lambda: False)
    c = make_client()
    signup(c, email="plus@example.com")
    make_plus(db_session, "plus@example.com")
    body = c.post("/api/trip-plan", json=BODY).json()
    assert body["why"] is None and body["sections"]
    assert planner["calls"] == 0
