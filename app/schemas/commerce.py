from datetime import datetime
from decimal import Decimal
from pydantic import BaseModel, Field


class RestaurantSummary(BaseModel):
    id: str
    source_id: str
    name: str
    description: str | None
    cuisine: str | None
    city: str | None
    address: str | None
    rating: Decimal | None
    hours: str | None
    is_open: bool
    delivery_fee: Decimal
    avg_prep_time_mins: int | None


class DishOut(BaseModel):
    id: str
    source_id: str
    restaurant_id: str
    name: str
    description: str | None
    price: Decimal
    diet_classification: str
    ingredients: list[str] | None
    allergens: list[str] | None
    spice_level: str | None
    prep_time_mins: int | None
    is_available: bool


class CartItemOut(BaseModel):
    id: str
    dish_id: str
    dish_name: str
    quantity: int
    unit_price: Decimal
    line_total: Decimal


class CartSummary(BaseModel):
    id: str
    restaurant_id: str | None
    restaurant_name: str | None
    version: int
    items: list[CartItemOut]
    subtotal: Decimal
    delivery_fee: Decimal
    total: Decimal


class AddCartItemRequest(BaseModel):
    dish_id: str
    quantity: int = Field(default=1, ge=1, le=50)


class UpdateCartItemRequest(BaseModel):
    quantity: int = Field(..., ge=1, le=50)


class OrderPreviewResponse(BaseModel):
    confirmation_id: str
    expires_at: datetime
    restaurant_id: str
    restaurant_name: str
    items: list[CartItemOut]
    subtotal: Decimal
    delivery_fee: Decimal
    total: Decimal
    delivery_address: str | None
    requires_budget_approval: bool
    budget_warning: str | None = None


class PlaceOrderRequest(BaseModel):
    confirmation_id: str


class OrderStatusEventOut(BaseModel):
    old_status: str | None
    new_status: str
    occurred_at: datetime
    source: str
    reason: str | None


class OrderItemOut(BaseModel):
    dish_id: str | None
    name: str
    unit_price: Decimal
    quantity: int
    subtotal: Decimal


class OrderOut(BaseModel):
    id: str
    restaurant_id: str
    status: str
    subtotal: Decimal
    delivery_fee: Decimal
    total: Decimal
    delivery_address_snapshot: str | None
    created_at: datetime
    items: list[OrderItemOut]
    status_events: list[OrderStatusEventOut]
