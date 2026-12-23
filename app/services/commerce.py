from datetime import datetime, timedelta, timezone
from decimal import Decimal
import secrets

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.config import get_settings
from app.models.entities import (
    Cart,
    CartItem,
    Dish,
    Order,
    OrderConfirmation,
    OrderItem,
    OrderStatusEvent,
    Restaurant,
    User,
)
from app.schemas.commerce import (
    CartItemOut,
    CartSummary,
    DishOut,
    OrderItemOut,
    OrderOut,
    OrderPreviewResponse,
    OrderStatusEventOut,
    RestaurantSummary,
)
from app.services.safety import SafetyViolationError, validate_dish_safety

HIGH_BUDGET_THRESHOLD = Decimal("2000.00")

ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    "PLACED": {"ACCEPTED", "CANCELLED"},
    "ACCEPTED": {"PREPARING", "CANCELLED"},
    "PREPARING": {"OUT_FOR_DELIVERY"},
    "OUT_FOR_DELIVERY": {"DELIVERED"},
    "DELIVERED": set(),
    "CANCELLED": set(),
}


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _ensure_tz(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


def search_restaurants(
    db: Session,
    *,
    city: str | None = None,
    cuisine: str | None = None,
    query: str | None = None,
    is_open: bool | None = None,
    limit: int = 20,
    offset: int = 0,
) -> list[RestaurantSummary]:
    stmt = select(Restaurant)
    if city:
        stmt = stmt.where(Restaurant.city.ilike(f"%{city.strip()}%"))
    if cuisine:
        stmt = stmt.where(Restaurant.cuisine.ilike(f"%{cuisine.strip()}%"))
    if query:
        q = f"%{query.strip()}%"
        stmt = stmt.where(Restaurant.name.ilike(q) | Restaurant.cuisine.ilike(q))
    if is_open is not None:
        stmt = stmt.where(Restaurant.is_open == is_open)

    stmt = stmt.order_by(Restaurant.name.asc(), Restaurant.id.asc()).limit(min(max(limit, 1), 100)).offset(max(offset, 0))
    rows = db.scalars(stmt).all()
    return [
        RestaurantSummary(
            id=r.id,
            source_id=r.source_id,
            name=r.name,
            description=r.description,
            cuisine=r.cuisine,
            city=r.city,
            address=r.address,
            rating=r.rating,
            hours=r.hours,
            is_open=r.is_open,
            delivery_fee=r.delivery_fee,
            avg_prep_time_mins=r.avg_prep_time_mins,
        )
        for r in rows
    ]


def get_restaurant(db: Session, restaurant_id: str) -> RestaurantSummary:
    r = db.get(Restaurant, restaurant_id)
    if r is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Restaurant not found")
    return RestaurantSummary(
        id=r.id,
        source_id=r.source_id,
        name=r.name,
        description=r.description,
        cuisine=r.cuisine,
        city=r.city,
        address=r.address,
        rating=r.rating,
        hours=r.hours,
        is_open=r.is_open,
        delivery_fee=r.delivery_fee,
        avg_prep_time_mins=r.avg_prep_time_mins,
    )


def get_menu(db: Session, restaurant_id: str) -> list[DishOut]:
    r = db.get(Restaurant, restaurant_id)
    if r is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Restaurant not found")
    dishes = db.scalars(
        select(Dish).where(Dish.restaurant_id == restaurant_id).order_by(Dish.name.asc(), Dish.id.asc())
    ).all()
    return [
        DishOut(
            id=d.id,
            source_id=d.source_id,
            restaurant_id=d.restaurant_id,
            name=d.name,
            description=d.description,
            price=d.price,
            diet_classification=d.diet_classification,
            ingredients=d.ingredients,
            allergens=d.allergens,
            spice_level=d.spice_level,
            prep_time_mins=d.prep_time_mins,
            is_available=d.is_available,
        )
        for d in dishes
    ]


def _get_or_create_active_cart(db: Session, user_id: str) -> Cart:
    cart = db.scalar(
        select(Cart)
        .options(selectinload(Cart.items).selectinload(CartItem.dish), selectinload(Cart.restaurant))
        .where(Cart.user_id == user_id, Cart.status == "ACTIVE")
    )
    if cart is None:
        cart = Cart(user_id=user_id, status="ACTIVE", version=1)
        db.add(cart)
        db.commit()
        db.refresh(cart)
    return cart


def _build_cart_summary(cart: Cart) -> CartSummary:
    items_out: list[CartItemOut] = []
    subtotal = Decimal("0.00")
    for item in cart.items:
        line_total = (item.unit_price_snapshot * item.quantity).quantize(Decimal("0.01"))
        subtotal += line_total
        items_out.append(
            CartItemOut(
                id=item.id,
                dish_id=item.dish_id,
                dish_name=item.dish.name if item.dish else "Unknown Dish",
                quantity=item.quantity,
                unit_price=item.unit_price_snapshot,
                line_total=line_total,
            )
        )
    delivery_fee = cart.restaurant.delivery_fee if (cart.restaurant and items_out) else Decimal("0.00")
    total = (subtotal + delivery_fee).quantize(Decimal("0.01"))
    return CartSummary(
        id=cart.id,
        restaurant_id=cart.restaurant_id,
        restaurant_name=cart.restaurant.name if cart.restaurant else None,
        version=cart.version,
        items=items_out,
        subtotal=subtotal,
        delivery_fee=delivery_fee,
        total=total,
    )


def view_cart(db: Session, user: User) -> CartSummary:
    cart = _get_or_create_active_cart(db, user.id)
    return _build_cart_summary(cart)


def add_to_cart(db: Session, user: User, dish_id: str, quantity: int = 1) -> CartSummary:
    if quantity <= 0:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Quantity must be positive")

    dish = db.get(Dish, dish_id)
    if dish is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dish not found")
    if not dish.is_available:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"Dish '{dish.name}' is currently unavailable")

    restaurant = db.get(Restaurant, dish.restaurant_id)
    if restaurant is None or not restaurant.is_open:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Restaurant is currently closed")

    try:
        validate_dish_safety(user, dish)
    except SafetyViolationError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc

    cart = _get_or_create_active_cart(db, user.id)
    if cart.restaurant_id is not None and cart.restaurant_id != dish.restaurant_id and cart.items:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cart already contains items from another restaurant. Clear the cart before ordering from a new restaurant.",
        )

    cart.restaurant_id = dish.restaurant_id
    existing_item = next((i for i in cart.items if i.dish_id == dish.id), None)
    if existing_item is not None:
        existing_item.quantity += quantity
        existing_item.unit_price_snapshot = dish.price
    else:
        db.add(
            CartItem(
                cart_id=cart.id,
                dish_id=dish.id,
                quantity=quantity,
                unit_price_snapshot=dish.price,
            )
        )
    cart.version += 1
    db.commit()
    db.expire_all()
    return view_cart(db, user)


def update_cart_item(db: Session, user: User, item_id: str, quantity: int) -> CartSummary:
    if quantity <= 0:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Quantity must be positive")
    cart = _get_or_create_active_cart(db, user.id)
    item = next((i for i in cart.items if i.id == item_id), None)
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cart item not found")
    item.quantity = quantity
    item.unit_price_snapshot = item.dish.price
    cart.version += 1
    db.commit()
    db.expire_all()
    return view_cart(db, user)


def remove_cart_item(db: Session, user: User, item_id: str) -> CartSummary:
    cart = _get_or_create_active_cart(db, user.id)
    item = next((i for i in cart.items if i.id == item_id), None)
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cart item not found")
    db.delete(item)
    if len(cart.items) <= 1:
        cart.restaurant_id = None
    cart.version += 1
    db.commit()
    db.expire_all()
    return view_cart(db, user)


def clear_cart(db: Session, user: User) -> CartSummary:
    cart = _get_or_create_active_cart(db, user.id)
    for item in list(cart.items):
        db.delete(item)
    cart.restaurant_id = None
    cart.version += 1
    db.commit()
    db.expire_all()
    return view_cart(db, user)


def preview_order(db: Session, user: User, delivery_address: str | None = None) -> OrderPreviewResponse:
    cart = _get_or_create_active_cart(db, user.id)
    if not cart.items or cart.restaurant_id is None or cart.restaurant is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cart is empty")
    if not cart.restaurant.is_open:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Restaurant is currently closed")

    for item in cart.items:
        if not item.dish.is_available:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Dish '{item.dish.name}' is no longer available",
            )
        try:
            validate_dish_safety(user, item.dish)
        except SafetyViolationError as exc:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc

    summary = _build_cart_summary(cart)
    addr = delivery_address or user.address
    requires_budget_approval = summary.total > HIGH_BUDGET_THRESHOLD
    budget_warning = (
        f"Order total ₹{summary.total} exceeds ₹{HIGH_BUDGET_THRESHOLD}. Explicit additional approval is required."
        if requires_budget_approval
        else None
    )

    settings = get_settings()
    expires_at = _utcnow() + timedelta(minutes=settings.CONFIRMATION_TTL_MINUTES)
    confirmation_id = secrets.token_urlsafe(32)

    snapshot = {
        "restaurant_id": summary.restaurant_id,
        "restaurant_name": summary.restaurant_name,
        "items": [i.model_dump(mode="json") for i in summary.items],
        "subtotal": str(summary.subtotal),
        "delivery_fee": str(summary.delivery_fee),
        "total": str(summary.total),
        "delivery_address": addr,
    }

    confirmation = OrderConfirmation(
        id=confirmation_id,
        user_id=user.id,
        cart_id=cart.id,
        cart_version=cart.version,
        preview_snapshot=snapshot,
        expires_at=expires_at,
    )
    db.add(confirmation)
    db.commit()

    return OrderPreviewResponse(
        confirmation_id=confirmation_id,
        expires_at=expires_at,
        restaurant_id=summary.restaurant_id or "",
        restaurant_name=summary.restaurant_name or "",
        items=summary.items,
        subtotal=summary.subtotal,
        delivery_fee=summary.delivery_fee,
        total=summary.total,
        delivery_address=addr,
        requires_budget_approval=requires_budget_approval,
        budget_warning=budget_warning,
    )


def place_order(db: Session, user: User, confirmation_id: str) -> OrderOut:
    confirmation = db.get(OrderConfirmation, confirmation_id)
    if confirmation is None or confirmation.user_id != user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invalid confirmation ID")
    if confirmation.consumed_at is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Confirmation ID has already been used")
    if _utcnow() > _ensure_tz(confirmation.expires_at):
        raise HTTPException(status_code=status.HTTP_410_GONE, detail="Confirmation ID has expired")

    cart = db.scalar(
        select(Cart)
        .options(selectinload(Cart.items).selectinload(CartItem.dish), selectinload(Cart.restaurant))
        .where(Cart.id == confirmation.cart_id, Cart.user_id == user.id)
    )
    if cart is None or cart.status != "ACTIVE" or not cart.items or cart.restaurant is None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Cart is no longer active or empty")
    if cart.version != confirmation.cart_version:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cart has changed since preview. Please preview the order again.",
        )
    if not cart.restaurant.is_open:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Restaurant is currently closed")

    summary = _build_cart_summary(cart)
    now = _utcnow()
    confirmation.consumed_at = now

    order = Order(
        user_id=user.id,
        restaurant_id=cart.restaurant.id,
        status="PLACED",
        subtotal=summary.subtotal,
        delivery_fee=summary.delivery_fee,
        total=summary.total,
        delivery_address_snapshot=confirmation.preview_snapshot.get("delivery_address"),
    )
    db.add(order)
    db.flush()

    for item in cart.items:
        line_total = (item.unit_price_snapshot * item.quantity).quantize(Decimal("0.01"))
        db.add(
            OrderItem(
                order_id=order.id,
                dish_id=item.dish_id,
                name_snapshot=item.dish.name,
                unit_price_snapshot=item.unit_price_snapshot,
                quantity=item.quantity,
                subtotal=line_total,
            )
        )

    db.add(
        OrderStatusEvent(
            order_id=order.id,
            old_status=None,
            new_status="PLACED",
            occurred_at=now,
            source="checkout",
            reason="Order placed after explicit user confirmation",
        )
    )

    cart.status = "ORDERED"
    db.commit()
    return track_order(db, user, order.id)


def _to_order_out(order: Order) -> OrderOut:
    return OrderOut(
        id=order.id,
        restaurant_id=order.restaurant_id,
        status=order.status,
        subtotal=order.subtotal,
        delivery_fee=order.delivery_fee,
        total=order.total,
        delivery_address_snapshot=order.delivery_address_snapshot,
        created_at=order.created_at,
        items=[
            OrderItemOut(
                dish_id=i.dish_id,
                name=i.name_snapshot,
                unit_price=i.unit_price_snapshot,
                quantity=i.quantity,
                subtotal=i.subtotal,
            )
            for i in order.items
        ],
        status_events=[
            OrderStatusEventOut(
                old_status=e.old_status,
                new_status=e.new_status,
                occurred_at=e.occurred_at,
                source=e.source,
                reason=e.reason,
            )
            for e in order.status_events
        ],
    )


def list_orders(db: Session, user: User) -> list[OrderOut]:
    orders = db.scalars(
        select(Order)
        .options(selectinload(Order.items), selectinload(Order.status_events))
        .where(Order.user_id == user.id)
        .order_by(Order.created_at.desc())
    ).all()
    return [_to_order_out(o) for o in orders]


def track_order(db: Session, user: User, order_id: str) -> OrderOut:
    order = db.scalar(
        select(Order)
        .options(selectinload(Order.items), selectinload(Order.status_events))
        .where(Order.id == order_id, Order.user_id == user.id)
    )
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
    return _to_order_out(order)


def transition_order_status(
    db: Session,
    order: Order,
    new_status: str,
    *,
    source: str = "system",
    reason: str | None = None,
) -> Order:
    allowed = ALLOWED_TRANSITIONS.get(order.status, set())
    if new_status not in allowed:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot transition order from '{order.status}' to '{new_status}'",
        )
    old_status = order.status
    order.status = new_status
    db.add(
        OrderStatusEvent(
            order_id=order.id,
            old_status=old_status,
            new_status=new_status,
            occurred_at=_utcnow(),
            source=source,
            reason=reason,
        )
    )
    db.commit()
    db.refresh(order)
    return order


def cancel_order(db: Session, user: User, order_id: str, reason: str | None = None) -> OrderOut:
    order = db.scalar(
        select(Order)
        .options(selectinload(Order.items), selectinload(Order.status_events))
        .where(Order.id == order_id, Order.user_id == user.id)
    )
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
    transition_order_status(db, order, "CANCELLED", source="user", reason=reason or "Cancelled by user")
    return track_order(db, user, order.id)
