"""Pure business logic: discount computation, stock status, state machine."""
from .errors import ApiError
from .schemas import OrderStatus, StockStatus


def stock_status_of(stock: int) -> StockStatus:
    """Server-defined stock buckets (documented in README).

    - out_of_stock: stock == 0
    - low_stock:    1 <= stock <= 5
    - normal:       stock > 5
    """
    if stock == 0:
        return StockStatus.OUT_OF_STOCK
    if stock <= 5:
        return StockStatus.LOW_STOCK
    return StockStatus.NORMAL


def compute_discount(subtotal_cents: int, customer_type: str) -> int:
    """VIP with subtotal >= 20000 cents gets 10% off.

    Formula: (subtotal_cents + 5) // 10  (round-half-up to whole cents).
    Regular customers always get 0.
    """
    if customer_type == "vip" and subtotal_cents >= 20000:
        return (subtotal_cents + 5) // 10
    return 0


# Allowed status transitions: source -> set of allowed targets
ALLOWED_TRANSITIONS: dict[OrderStatus, set[OrderStatus]] = {
    OrderStatus.PENDING: {OrderStatus.PAID, OrderStatus.CANCELLED},
    OrderStatus.PAID: {OrderStatus.SHIPPED},
    OrderStatus.SHIPPED: set(),
    OrderStatus.CANCELLED: set(),
}


def validate_transition(current: OrderStatus, target: OrderStatus) -> None:
    if target not in ALLOWED_TRANSITIONS.get(current, set()):
        raise ApiError(
            status_code=409,
            code="INVALID_STATUS_TRANSITION",
            message=f"Cannot transition order from {current.value} to {target.value}",
            details=[{"current_status": current.value, "target_status": target.value}],
        )
