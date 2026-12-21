"""Build the trip planner's fact bundles and prompts for every test request,
on this machine's database, with the live NWS forecast.

    python -m tools.trip_plan.build F:/tmp/trip/bundles.json [tx,ga,...]

With a list of id prefixes, only those cases are built, and merged into the
file's other cases if it exists.

The model is not called here (tools/trip_plan/run_on_server.py does that)."""
from __future__ import annotations

import json
import os
import sys
import time

from app.db.session import SessionLocal
from app.knowledge.species_guides import get_guide
from app.services import trip_plan as tp
from tools.trip_plan.cases import CASES


def main(out: str, only: str = "") -> int:
    prefixes = tuple(x for x in only.split(",") if x)
    rows = []
    with SessionLocal() as db:
        for cid, place, day, options, fish, lang, note in CASES:
            if prefixes and not cid.startswith(prefixes):
                continue
            if fish and get_guide(fish) is None:
                raise SystemExit(f"{cid}: no guide for {fish}")
            started = time.perf_counter()
            req = tp.TripRequest(place, day, frozenset(options), get_guide(fish).common_name if fish else None, lang)
            b = tp.gather(db, req)
            row = {"id": cid, "note": note, "bundle": b.to_json(), "gather_ms": round((time.perf_counter() - started) * 1000)}
            if b.refusal:
                row["reply"] = tp.refusal_text(b)
            else:
                row["system"], row["user"] = tp.prompts(b)
            rows.append(row)
            print(cid, b.refusal or f"{len(b.spots)} spots, {len(b.facts)} facts, {len(row.get('user', ''))} chars",
                  [s["name"] for s in b.spots], b.missing[:-1])
            time.sleep(1.0)  # NWS asks for a light touch
    if prefixes and os.path.exists(out):
        new = {r["id"] for r in rows}
        old = [r for r in json.load(open(out, encoding="utf-8")) if r["id"] not in new]
        order = [c[0] for c in CASES]
        rows = sorted(old + rows, key=lambda r: order.index(r["id"]))
    with open(out, "w", encoding="utf-8") as f:
        json.dump(rows, f, ensure_ascii=False, indent=1, default=str)
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:3]))
