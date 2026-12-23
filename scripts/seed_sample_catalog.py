from app.core.database import SessionLocal
from scripts.import_dataset import import_dishes, import_restaurants

SAMPLE_RESTAURANTS = [
    {
        "source_id": "tg-rest-1",
        "name": "Green Leaf Kitchen",
        "description": "Fresh South Indian vegetarian & Jain specialties",
        "cuisine": "South Indian",
        "city": "Chennai",
        "address": "12 Anna Salai, Chennai",
        "rating": "4.6",
        "hours": "07:00 - 22:30",
        "is_open": True,
        "delivery_fee": "20.00",
        "avg_prep_time_mins": 20,
    },
    {
        "source_id": "tg-rest-2",
        "name": "Spice Garden",
        "description": "Classic North Indian curries, biryanis, and tandoor",
        "cuisine": "North Indian",
        "city": "Chennai",
        "address": "45 T Nagar, Chennai",
        "rating": "4.4",
        "hours": "11:00 - 23:00",
        "is_open": True,
        "delivery_fee": "30.00",
        "avg_prep_time_mins": 25,
    },
    {
        "source_id": "tg-rest-3",
        "name": "Bowl & Harvest",
        "description": "Healthy breakfast bowls, salads, and protein plates",
        "cuisine": "Healthy",
        "city": "Chennai",
        "address": "8 Adyar Main Rd, Chennai",
        "rating": "4.7",
        "hours": "08:00 - 21:30",
        "is_open": True,
        "delivery_fee": "15.00",
        "avg_prep_time_mins": 15,
    },
]

SAMPLE_DISHES = [
    {"source_id": "tg-d-1", "restaurant_source_id": "tg-rest-1", "name": "Masala Dosa", "price": "120.00", "diet": "veg", "allergens": [], "ingredients": ["rice", "lentils", "potato"], "spice_level": "medium", "prep_time_mins": 15},
    {"source_id": "tg-d-2", "restaurant_source_id": "tg-rest-1", "name": "Jain Plain Dosa", "price": "100.00", "diet": "jain", "allergens": [], "ingredients": ["rice", "lentils"], "spice_level": "mild", "prep_time_mins": 12},
    {"source_id": "tg-d-3", "restaurant_source_id": "tg-rest-1", "name": "Peanut Chutney Idli", "price": "90.00", "diet": "veg", "allergens": ["peanuts"], "ingredients": ["rice", "peanuts", "chili"], "spice_level": "medium", "prep_time_mins": 10},
    {"source_id": "tg-d-4", "restaurant_source_id": "tg-rest-2", "name": "Paneer Butter Masala", "price": "260.00", "diet": "veg", "allergens": ["dairy"], "ingredients": ["paneer", "tomato", "butter"], "spice_level": "mild", "prep_time_mins": 20},
    {"source_id": "tg-d-5", "restaurant_source_id": "tg-rest-2", "name": "Egg Biryani", "price": "220.00", "diet": "eggetarian", "allergens": ["egg"], "ingredients": ["rice", "egg", "spices"], "spice_level": "medium", "prep_time_mins": 25},
    {"source_id": "tg-d-6", "restaurant_source_id": "tg-rest-2", "name": "Chicken Tikka Masala", "price": "320.00", "diet": "nonveg", "allergens": ["dairy"], "ingredients": ["chicken", "tomato", "cream"], "spice_level": "medium", "prep_time_mins": 25},
    {"source_id": "tg-d-7", "restaurant_source_id": "tg-rest-3", "name": "Quinoa Avocado Bowl", "price": "280.00", "diet": "veg", "allergens": [], "ingredients": ["quinoa", "avocado", "greens"], "spice_level": "mild", "prep_time_mins": 15},
    {"source_id": "tg-d-8", "restaurant_source_id": "tg-rest-3", "name": "Thai Peanut Salad", "price": "240.00", "diet": "veg", "allergens": ["peanuts"], "ingredients": ["greens", "peanuts", "lime"], "spice_level": "medium", "prep_time_mins": 12},
]


def main() -> None:
    db = SessionLocal()
    try:
        r_stats = import_restaurants(db, SAMPLE_RESTAURANTS)
        d_stats = import_dishes(db, SAMPLE_DISHES)
        print("Seeded Restaurants:", r_stats)
        print("Seeded Dishes:", d_stats)
    finally:
        db.close()


if __name__ == "__main__":
    main()
