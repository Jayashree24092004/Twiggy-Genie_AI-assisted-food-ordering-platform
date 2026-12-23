import argparse
import csv
from decimal import Decimal
import json
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import SessionLocal
from app.models.entities import Dish, Restaurant


def _load_records(file_path: Path) -> list[dict[str, Any]]:
    if file_path.suffix.lower() == ".json":
        data = json.loads(file_path.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else data.get("items", [])
    if file_path.suffix.lower() == ".csv":
        with file_path.open("r", encoding="utf-8", newline="") as f:
            return list(csv.DictReader(f))
    return []


def _parse_list(val: Any) -> list[str] | None:
    if val is None or val == "":
        return None
    if isinstance(val, list):
        return [str(x).strip() for x in val if str(x).strip()]
    if isinstance(val, str):
        return [x.strip() for x in val.split(",") if x.strip()]
    return None


def import_restaurants(db: Session, records: list[dict[str, Any]]) -> dict[str, int]:
    stats = {"read": len(records), "inserted": 0, "updated": 0, "rejected": 0}
    for row in records:
        source_id = str(row.get("source_id") or row.get("id") or "").strip()
        name = str(row.get("name") or "").strip()
        if not source_id or not name:
            stats["rejected"] += 1
            continue

        existing = db.scalar(select(Restaurant).where(Restaurant.source_id == source_id))
        if existing is None:
            db.add(
                Restaurant(
                    source_id=source_id,
                    name=name,
                    description=row.get("description"),
                    cuisine=row.get("cuisine"),
                    city=row.get("city"),
                    address=row.get("address"),
                    rating=Decimal(str(row["rating"])) if row.get("rating") not in (None, "") else None,
                    hours=row.get("hours"),
                    is_open=bool(row.get("is_open", True)),
                    delivery_fee=Decimal(str(row.get("delivery_fee", "0.00"))),
                    avg_prep_time_mins=int(row["avg_prep_time_mins"]) if row.get("avg_prep_time_mins") not in (None, "") else None,
                )
            )
            stats["inserted"] += 1
        else:
            existing.name = name
            existing.description = row.get("description", existing.description)
            existing.cuisine = row.get("cuisine", existing.cuisine)
            existing.city = row.get("city", existing.city)
            existing.is_open = bool(row.get("is_open", existing.is_open))
            stats["updated"] += 1
    db.commit()
    return stats


def import_dishes(db: Session, records: list[dict[str, Any]]) -> dict[str, int]:
    stats = {"read": len(records), "inserted": 0, "updated": 0, "rejected": 0}
    for row in records:
        source_id = str(row.get("source_id") or row.get("id") or "").strip()
        rest_source_id = str(row.get("restaurant_source_id") or row.get("restaurant_id") or "").strip()
        name = str(row.get("name") or "").strip()
        if not source_id or not rest_source_id or not name or row.get("price") in (None, ""):
            stats["rejected"] += 1
            continue

        restaurant = db.scalar(select(Restaurant).where(Restaurant.source_id == rest_source_id))
        if restaurant is None:
            stats["rejected"] += 1
            continue

        existing = db.scalar(select(Dish).where(Dish.source_id == source_id))
        diet = str(row.get("diet_classification") or row.get("diet") or "unknown").strip().lower()
        allergens = _parse_list(row.get("allergens"))
        ingredients = _parse_list(row.get("ingredients"))

        if existing is None:
            db.add(
                Dish(
                    source_id=source_id,
                    restaurant_id=restaurant.id,
                    name=name,
                    description=row.get("description"),
                    price=Decimal(str(row["price"])),
                    diet_classification=diet,
                    ingredients=ingredients,
                    allergens=allergens,
                    spice_level=row.get("spice_level"),
                    prep_time_mins=int(row["prep_time_mins"]) if row.get("prep_time_mins") not in (None, "") else None,
                    is_available=bool(row.get("is_available", True)),
                )
            )
            stats["inserted"] += 1
        else:
            existing.name = name
            existing.price = Decimal(str(row["price"]))
            existing.diet_classification = diet
            existing.allergens = allergens
            existing.ingredients = ingredients
            existing.is_available = bool(row.get("is_available", existing.is_available))
            stats["updated"] += 1
    db.commit()
    return stats


def main() -> None:
    parser = argparse.ArgumentParser(description="Idempotent dataset importer for Twiggy Genie.")
    parser.add_argument("--restaurants", type=Path, required=True, help="Path to restaurants JSON/CSV")
    parser.add_argument("--dishes", type=Path, required=True, help="Path to dishes JSON/CSV")
    args = parser.parse_args()

    db = SessionLocal()
    try:
        r_stats = import_restaurants(db, _load_records(args.restaurants))
        d_stats = import_dishes(db, _load_records(args.dishes))
        print("Restaurants:", r_stats)
        print("Dishes:", d_stats)
    finally:
        db.close()


if __name__ == "__main__":
    main()
