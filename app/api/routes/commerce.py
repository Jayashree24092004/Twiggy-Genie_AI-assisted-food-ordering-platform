from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.entities import User
from app.schemas.commerce import (
    AddCartItemRequest,
    CartSummary,
    DishOut,
    OrderOut,
    OrderPreviewResponse,
    PlaceOrderRequest,
    RestaurantSummary,
    UpdateCartItemRequest,
)
from app.services import commerce

router = APIRouter(tags=["commerce"])


@router.get("/api/restaurants", response_model=list[RestaurantSummary])
def list_restaurants(
    city: str | None = None,
    cuisine: str | None = None,
    query: str | None = None,
    is_open: bool | None = None,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> list[RestaurantSummary]:
    return commerce.search_restaurants(
        db, city=city, cuisine=cuisine, query=query, is_open=is_open, limit=limit, offset=offset
    )


@router.get("/api/restaurants/{restaurant_id}", response_model=RestaurantSummary)
def get_restaurant(restaurant_id: str, db: Session = Depends(get_db)) -> RestaurantSummary:
    return commerce.get_restaurant(db, restaurant_id)


@router.get("/api/restaurants/{restaurant_id}/menu", response_model=list[DishOut])
def get_restaurant_menu(restaurant_id: str, db: Session = Depends(get_db)) -> list[DishOut]:
    return commerce.get_menu(db, restaurant_id)


@router.get("/api/cart", response_model=CartSummary)
def get_cart(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> CartSummary:
    return commerce.view_cart(db, user)


@router.post("/api/cart/items", response_model=CartSummary)
def add_cart_item(
    payload: AddCartItemRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CartSummary:
    return commerce.add_to_cart(db, user, payload.dish_id, payload.quantity)


@router.patch("/api/cart/items/{item_id}", response_model=CartSummary)
def update_cart_item(
    item_id: str,
    payload: UpdateCartItemRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CartSummary:
    return commerce.update_cart_item(db, user, item_id, payload.quantity)


@router.delete("/api/cart/items/{item_id}", response_model=CartSummary)
def delete_cart_item(
    item_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CartSummary:
    return commerce.remove_cart_item(db, user, item_id)


@router.delete("/api/cart", response_model=CartSummary)
def clear_cart(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> CartSummary:
    return commerce.clear_cart(db, user)


@router.post("/api/orders/preview", response_model=OrderPreviewResponse)
def preview_order(
    delivery_address: str | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrderPreviewResponse:
    return commerce.preview_order(db, user, delivery_address=delivery_address)


@router.post("/api/orders", response_model=OrderOut)
def place_order(
    payload: PlaceOrderRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrderOut:
    return commerce.place_order(db, user, payload.confirmation_id)


@router.get("/api/orders", response_model=list[OrderOut])
def list_orders(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> list[OrderOut]:
    return commerce.list_orders(db, user)


@router.get("/api/orders/{order_id}", response_model=OrderOut)
def get_order(order_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> OrderOut:
    return commerce.track_order(db, user, order_id)


@router.post("/api/orders/{order_id}/cancel", response_model=OrderOut)
def cancel_order(
    order_id: str,
    reason: str | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrderOut:
    return commerce.cancel_order(db, user, order_id, reason=reason)
