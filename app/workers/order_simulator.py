from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.entities import Order
from app.services.commerce import transition_order_status

NEXT_STATE: dict[str, str] = {
    "PLACED": "ACCEPTED",
    "ACCEPTED": "PREPARING",
    "PREPARING": "OUT_FOR_DELIVERY",
    "OUT_FOR_DELIVERY": "DELIVERED",
}


def advance_orders_once(db: Session) -> int:
    """Advance all eligible active orders by one lifecycle state."""
    orders = db.scalars(
        select(Order).where(Order.status.in_(list(NEXT_STATE.keys())))
    ).all()
    count = 0
    for order in orders:
        next_state = NEXT_STATE.get(order.status)
        if next_state:
            transition_order_status(
                db,
                order,
                next_state,
                source="simulator",
                reason=f"Simulated progression to {next_state}",
            )
            count += 1
    return count
