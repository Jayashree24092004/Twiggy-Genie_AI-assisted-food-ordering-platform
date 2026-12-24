"""One-time script to backfill diet_classification for dishes marked 'unknown'.

Uses keyword heuristics on dish names to assign a sensible diet class so that
veg/jain users are not blocked from ordering clearly-veg dishes (e.g. 'Veg Dum Biryani').

Run:
    python scripts/fix_diet_classifications.py
"""
import re
import sys
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.database import SessionLocal
from app.models.entities import Dish

# (regex pattern, diet_classification) — first match wins
VEG_KEYWORDS = [
    r"\bveg\b", r"\bpaneer\b", r"\bdosa\b", r"\bidli\b", r"\buttapam\b",
    r"\baloo\b", r"\bgobi\b", r"\bdal\b", r"\bchana\b", r"\brajma\b",
    r"\bkadai paneer\b", r"\bmalai kofta\b", r"\bnavratan\b", r"\bbaingan\b",
    r"\bpalak\b", r"\bbhindi\b", r"\bkheer\b", r"\bgulab\b", r"\bjuice\b",
    r"\blassi\b", r"\bchaas\b", r"\bmasala tea\b",
]
NONVEG_KEYWORDS = [
    r"\bchicken\b", r"\bmutton\b", r"\blamb\b", r"\bbeef\b", r"\bpork\b",
    r"\bfish\b", r"\bprawn\b", r"\bshrimp\b", r"\bcrab\b", r"\begg\b",
    r"\bkeema\b", r"\bkabab\b", r"\btandoori chicken\b",
]
JAIN_KEYWORDS = [
    r"\bjain\b",
]


def classify(name: str) -> str | None:
    n = name.lower()
    for pat in JAIN_KEYWORDS:
        if re.search(pat, n):
            return "jain"
    for pat in VEG_KEYWORDS:
        if re.search(pat, n):
            return "veg"
    for pat in NONVEG_KEYWORDS:
        if re.search(pat, n):
            return "nonveg"
    return None


def main() -> None:
    db: Session = SessionLocal()
    try:
        unknown = db.scalars(
            select(Dish).where(Dish.diet_classification == "unknown")
        ).all()
        print(f"Found {len(unknown)} dishes with diet_classification='unknown'")

        updated = 0
        for dish in unknown:
            new_diet = classify(dish.name)
            if new_diet is None:
                print(f"  SKIP  '{dish.name}' — no keyword match")
                continue
            dish.diet_classification = new_diet
            print(f"  UPDATE '{dish.name}' -> {new_diet}")
            updated += 1

        db.commit()
        print(f"\nUpdated {updated}/{len(unknown)} dishes.")
    finally:
        db.close()


if __name__ == "__main__":
    main()
