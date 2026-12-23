from app.models.entities import Dish, User

ALLOWED_DIETS_BY_PROFILE: dict[str, set[str]] = {
    "jain": {"jain"},
    "veg": {"veg", "jain"},
    "eggetarian": {"veg", "jain", "eggetarian"},
    "nonveg": {"veg", "jain", "eggetarian", "nonveg"},
}


class SafetyViolationError(ValueError):
    """Raised when a dish violates a user's dietary or allergen constraints."""


def validate_dish_safety(user: User, dish: Dish) -> None:
    """Enforce conservative server-side diet and allergen checks."""
    user_diet = (user.diet or "nonveg").strip().lower()
    dish_diet = (dish.diet_classification or "unknown").strip().lower()

    if user_diet != "nonveg":
        allowed = ALLOWED_DIETS_BY_PROFILE.get(user_diet, set())
        if dish_diet not in allowed:
            raise SafetyViolationError(
                f"Dish '{dish.name}' has diet classification '{dish_diet}', "
                f"which is not compatible with your '{user_diet}' profile."
            )

    user_allergens = [a.strip().lower() for a in (user.allergens or []) if a.strip()]
    if user_allergens:
        if dish.allergens is None:
            raise SafetyViolationError(
                f"Dish '{dish.name}' has unknown allergen metadata and cannot be verified safe for {user_allergens}."
            )
        dish_allergens_lower = [a.strip().lower() for a in dish.allergens]
        dish_ingredients_lower = [i.strip().lower() for i in (dish.ingredients or [])]

        for allergen in user_allergens:
            if any(allergen in da for da in dish_allergens_lower) or any(
                allergen in ing for ing in dish_ingredients_lower
            ):
                raise SafetyViolationError(
                    f"Dish '{dish.name}' may contain your allergen '{allergen}'."
                )
