"""Order creation, status transitions, listing, and atomic stock management.

Key invariants:
1. Atomic stock deduction: all items checked + decremented in one transaction;
   any shortfall rolls back the entire order (no partial deduction).
2. Concurrent requests: SQLite BEGIN IMMEDIATE acquires a write lock before
   any read, so two requests racing for the last unit cannot both succeed.
3. Stock restore on cancel: guarded by stock_restored flag; only once.
4. Snapshots: product_name_snapshot and unit_price_cents_snapshot are copied
   at creation time and never recomputed from the products table.
"""
import sqlite3
from datetime import datetime, timezone
from typing import Optional

from .business import compute_discount, validate_transition
from .db import connect
from .errors import ApiError
from .schemas import (
    CustomerType,
    OrderCreate,
    OrderOut,
    OrderStatus,
    PaginatedOrders,
    ProductOut,
)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


# ---------- helpers ----------

def _order_items(conn, order_id: int) -> list:
    rows = conn.execute(
        """SELECT product_id, quantity, product_name_snapshot,
                  unit_price_cents_snapshot, subtotal_cents
           FROM order_items WHERE order_id = ? ORDER BY id ASC""",
        (order_id,),
    ).fetchall()
    return [
        {
            "product_id": r["product_id"],
            "quantity": r["quantity"],
            "product_name_snapshot": r["product_name_snapshot"],
            "unit_price_cents_snapshot": r["unit_price_cents_snapshot"],
            "subtotal_cents": r["subtotal_cents"],
        }
        for r in rows
    ]


def _row_to_order(row, items: list) -> OrderOut:
    from .schemas import OrderItemOut
    return OrderOut(
        id=row["id"],
        customer_name=row["customer_name"],
        customer_type=CustomerType(row["customer_type"]),
        items=[OrderItemOut(**item) for item in items],
        subtotal_cents=row["subtotal_cents"],
        discount_cents=row["discount_cents"],
        total_cents=row["total_cents"],
        status=OrderStatus(row["status"]),
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


# ---------- create ----------

def _get_conn(db_path: str) -> sqlite3.Connection:
    """Open a raw connection (caller must close)."""
    conn = sqlite3.connect(db_path, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    conn.execute("PRAGMA busy_timeout = 5000")
    return conn


def create_order(db_path: str, data: OrderCreate) -> OrderOut:
    """Create order with atomic stock deduction.

    Steps (all inside one IMMEDIATE transaction):
    1. Merge duplicate product_ids in items.
    2. Verify each product exists (404 if not).
    3. Check stock >= required quantity for each product (409 if insufficient).
    4. Decrement stock.
    5. Compute subtotal, discount (VIP >= 20000 -> 10%), total.
    6. Insert order + order_items with price/name snapshots.
    """
    # Merge duplicate product_ids: sum quantities
    merged: dict[int, int] = {}
    for item in data.items:
        merged[item.product_id] = merged.get(item.product_id, 0) + item.quantity

    now = _now()
    conn = _get_conn(db_path)

    try:
        # BEGIN IMMEDIATE acquires a reserved lock immediately, preventing
        # concurrent writers from interleaving between our read and write.
        conn.execute("BEGIN IMMEDIATE")

        # Fetch and validate products + stock
        product_rows: dict[int, dict] = {}
        for pid in merged:
            row = conn.execute(
                "SELECT id, name, price_cents, stock FROM products WHERE id = ?", (pid,)
            ).fetchone()
            if row is None:
                conn.execute("ROLLBACK")
                raise ApiError(404, "PRODUCT_NOT_FOUND", f"Product {pid} not found", details=[{"product_id": pid}])
            product_rows[pid] = dict(row)

        # Check stock
        for pid, qty in merged.items():
            available = product_rows[pid]["stock"]
            if qty > available:
                conn.execute("ROLLBACK")
                raise ApiError(
                    409,
                    "INSUFFICIENT_STOCK",
                    f"Product {pid} ({product_rows[pid]['name']}): requested {qty}, available {available}",
                    details=[
                        {"product_id": pid, "requested": qty, "available": available},
                    ],
                )

        # Decrement stock
        for pid, qty in merged.items():
            conn.execute(
                "UPDATE products SET stock = stock - ?, updated_at = ? WHERE id = ?",
                (qty, now, pid),
            )

        # Compute totals
        subtotal_cents = 0
        order_items_data = []
        for pid, qty in merged.items():
            p = product_rows[pid]
            item_subtotal = p["price_cents"] * qty
            subtotal_cents += item_subtotal
            order_items_data.append({
                "product_id": pid,
                "quantity": qty,
                "product_name_snapshot": p["name"],
                "unit_price_cents_snapshot": p["price_cents"],
                "subtotal_cents": item_subtotal,
            })

        customer_type = data.customer_type.value
        discount_cents = compute_discount(subtotal_cents, customer_type)
        total_cents = subtotal_cents - discount_cents

        # Insert order
        cur = conn.execute(
            """INSERT INTO orders
               (customer_name, customer_type, subtotal_cents, discount_cents,
                total_cents, status, stock_restored, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, 'pending', 0, ?, ?)""",
            (data.customer_name, customer_type, subtotal_cents, discount_cents, total_cents, now, now),
        )
        order_id = cur.lastrowid

        for item in order_items_data:
            conn.execute(
                """INSERT INTO order_items
                   (order_id, product_id, quantity, product_name_snapshot,
                    unit_price_cents_snapshot, subtotal_cents)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (order_id, item["product_id"], item["quantity"],
                 item["product_name_snapshot"], item["unit_price_cents_snapshot"],
                 item["subtotal_cents"]),
            )

        conn.execute("COMMIT")

        # Re-fetch to return full order
        row = conn.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
        items = _order_items(conn, order_id)
        return _row_to_order(row, items)

    except ApiError:
        raise
    except Exception as exc:
        try:
            conn.execute("ROLLBACK")
        except Exception:
            pass
        raise ApiError(500, "INTERNAL_ERROR", str(exc))
    finally:
        conn.close()


# ---------- list / get ----------

def list_orders(
    db_path: str,
    page: int = 1,
    page_size: int = 20,
    status: Optional[str] = None,
) -> PaginatedOrders:
    conditions: list[str] = []
    params: list = []

    if status:
        conditions.append("status = ?")
        params.append(status)

    where = (" WHERE " + " AND ".join(conditions)) if conditions else ""

    with connect(db_path) as conn:
        total = conn.execute(f"SELECT COUNT(*) FROM orders{where}", params).fetchone()[0]
        offset = (page - 1) * page_size
        rows = conn.execute(
            f"SELECT * FROM orders{where} ORDER BY id DESC LIMIT ? OFFSET ?",
            params + [page_size, offset],
        ).fetchall()

        items = []
        for row in rows:
            order_items = _order_items(conn, row["id"])
            items.append(_row_to_order(row, order_items))

    total_pages = (total + page_size - 1) // page_size if total > 0 else 0
    return PaginatedOrders(items=items, total=total, page=page, page_size=page_size, total_pages=total_pages)


def get_order(db_path: str, order_id: int) -> OrderOut:
    with connect(db_path) as conn:
        row = conn.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
        if row is None:
            raise ApiError(404, "ORDER_NOT_FOUND", f"Order {order_id} not found")
        items = _order_items(conn, order_id)
    return _row_to_order(row, items)


# ---------- status transitions ----------

def transition_order(db_path: str, order_id: int, target: OrderStatus) -> OrderOut:
    """Apply a status transition with appropriate side effects.

    pending -> paid      : no side effects
    paid -> shipped      : no side effects
    pending -> cancelled : restore stock exactly once (stock_restored flag)
    """
    conn = _get_conn(db_path)
    try:
        conn.execute("BEGIN IMMEDIATE")

        row = conn.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
        if row is None:
            conn.execute("ROLLBACK")
            raise ApiError(404, "ORDER_NOT_FOUND", f"Order {order_id} not found")

        current = OrderStatus(row["status"])
        validate_transition(current, target)  # raises 409 if invalid

        now = _now()

        if target == OrderStatus.CANCELLED:
            # Guard: restore stock only once
            if row["stock_restored"]:
                conn.execute("ROLLBACK")
                raise ApiError(409, "STOCK_ALREADY_RESTORED", f"Order {order_id} stock already restored")

            items = _order_items(conn, order_id)
            for item in items:
                conn.execute(
                    "UPDATE products SET stock = stock + ?, updated_at = ? WHERE id = ?",
                    (item["quantity"], now, item["product_id"]),
                )
            conn.execute(
                "UPDATE orders SET status = ?, stock_restored = 1, updated_at = ? WHERE id = ?",
                (target.value, now, order_id),
            )
        else:
            conn.execute(
                "UPDATE orders SET status = ?, updated_at = ? WHERE id = ?",
                (target.value, now, order_id),
            )

        conn.execute("COMMIT")

        row = conn.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
        items = _order_items(conn, order_id)
        return _row_to_order(row, items)

    except ApiError:
        raise
    except Exception as exc:
        try:
            conn.execute("ROLLBACK")
        except Exception:
            pass
        raise ApiError(500, "INTERNAL_ERROR", str(exc))
    finally:
        conn.close()
