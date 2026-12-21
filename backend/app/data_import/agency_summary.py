"""The short "what the agency says" line on a lake an agency source verified.

OpenStreetMap lakes start with a line saying FishEye has nothing verified
about them. When a state agency import marks a lake verified, that line is
wrong, so the import rewrites it here from facts on record: the latest
stocking year, whether the agency lists the lake, and how many official
public access sites it has. Written by us from facts (data-sourcing rule 3),
in English like every other access summary.
"""
from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.waterbody import AccessPoint, SpeciesEvidence, Waterbody

AGENCY_NAMES = {
    "MI": "Michigan DNR",
    "NY": "New York State DEC",
    "PA": "Pennsylvania Fish and Boat Commission",
    "FL": "Florida Fish and Wildlife Conservation Commission",
    "NC": "North Carolina Wildlife Resources Commission",
    "WI": "Wisconsin DNR",
}


def agency_summary(db: Session, wb: Waterbody, agency: str) -> str:
    stocked = db.scalar(
        select(func.max(SpeciesEvidence.year)).where(
            SpeciesEvidence.waterbody_id == wb.id, SpeciesEvidence.kind == "stocking")
    )
    listed = db.scalar(
        select(func.count()).select_from(SpeciesEvidence).where(
            SpeciesEvidence.waterbody_id == wb.id, SpeciesEvidence.kind == "agency_list")
    )
    sites = db.scalar(
        select(func.count()).select_from(AccessPoint).where(
            AccessPoint.waterbody_id == wb.id, AccessPoint.public_status == "confirmed_public")
    ) or 0
    if stocked:
        first = f"{agency} stocked fish here in {stocked}."
    elif listed:
        first = f"{agency} lists the fish in this lake."
    else:
        first = f"{agency} manages this lake for fishing."
    if sites:
        second = f"Official lists show {sites} public access site{'s' if sites != 1 else ''} here."
    else:
        second = f"FishEye has no official access information for this lake yet: check with {agency} before you go."
    return f"{first} {second}"
