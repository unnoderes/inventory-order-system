"""Product CRUD with server-side validation.

Edit rules:
- SKU must be unique across all products (checked at DB level + here).
- price_cents must be > 0, stock must be >= 0.
- Editing a product never touches existing order item snapshots (they are
  stored in order_items at creation time and never recomputed).
"""
from datetime import datetime, timezone
from typing import Optional

from .business import stock_status_of
from .db import connect
from .errors import ApiError
from .schemas import ProductCreate, ProductOut, ProductUpdate


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _row_to_product(row) -> ProductOut:
    return ProductOut(
        id=row["id"],
        sku=row["sku"],
        name=row["name"],
        category=row["category"],
        price_cents=row["price_cents"],
        stock=row["stock"],
        stock_status=stock_status_of(row["stock"]),
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


def list_products(
    db_path: str,
    page: int = 1,
    page_size: int = 20,
    search: Optional[str] = None,
    category: Optional[str] = None,
    stock_status: Optional[str] = None,
):
    from .schemas import PaginatedProducts

    conditions: list[str] = []
    params: list = []

    if search:
        # Escape LIKE wildcards (!, %, _) so user input matches literally.
        # '!' is chosen as the escape char and must itself be doubled first.
        escaped = search.replace("!", "!!").replace("%", "!%").replace("_", "!_")
        conditions.append("(name LIKE ? ESCAPE '!' OR sku LIKE ? ESCAPE '!')")
        params.extend([f"%{escaped}%", f"%{escaped}%"])

    if category:
        conditions.append("category = ?")
        params.append(category)

    if stock_status:
        if stock_status == "out_of_stock":
            conditions.append("stock = 0")
        elif stock_status == "low_stock":
            conditions.append("stock > 0 AND stock <= 5")
        elif stock_status == "normal":
            conditions.append("stock > 5")
        else:
            raise ApiError(
                422,
                "INVALID_STOCK_STATUS",
                f"Invalid stock_status '{stock_status}'; must be one of: out_of_stock, low_stock, normal",
                details=[{"allowed": ["out_of_stock", "low_stock", "normal"], "received": stock_status}],
            )

    where = (" WHERE " + " AND ".join(conditions)) if conditions else ""

    with connect(db_path) as conn:
        total = conn.execute(
            f"SELECT COUNT(*) FROM products{where}", params
        ).fetchone()[0]

        offset = (page - 1) * page_size
        rows = conn.execute(
            f"SELECT * FROM products{where} ORDER BY id ASC LIMIT ? OFFSET ?",
            params + [page_size, offset],
        ).fetchall()

    items = [_row_to_product(r) for r in rows]
    total_pages = (total + page_size - 1) // page_size if total > 0 else 0
    return PaginatedProducts(items=items, total=total, page=page, page_size=page_size, total_pages=total_pages)


def get_product(db_path: str, product_id: int) -> ProductOut:
    with connect(db_path) as conn:
        row = conn.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()
    if row is None:
        raise ApiError(404, "PRODUCT_NOT_FOUND", f"Product {product_id} not found")
    return _row_to_product(row)


def create_product(db_path: str, data: ProductCreate) -> ProductOut:
    now = _now()
    try:
        with connect(db_path) as conn:
            cur = conn.execute(
                """INSERT INTO products (sku, name, category, price_cents, stock, created_at, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (data.sku, data.name, data.category, data.price_cents, data.stock, now, now),
            )
            conn.commit()
            new_id = cur.lastrowid
    except Exception as exc:
        if "UNIQUE constraint failed" in str(exc):
            raise ApiError(409, "SKU_DUPLICATE", f"SKU '{data.sku}' already exists", details=[{"sku": data.sku}])
        raise
    return get_product(db_path, new_id)


def update_product(db_path: str, product_id: int, data: ProductUpdate) -> ProductOut:
    existing = get_product(db_path, product_id)  # 404 if missing

    updates: dict = {}
    for field in ("sku", "name", "category", "price_cents", "stock"):
        val = getattr(data, field)
        if val is not None:
            updates[field] = val

    if not updates:
        raise ApiError(400, "NO_FIELDS_TO_UPDATE", "Provide at least one field to update")

    updates["updated_at"] = _now()

    set_clause = ", ".join(f"{k} = ?" for k in updates)
    params = list(updates.values()) + [product_id]

    try:
        with connect(db_path) as conn:
            conn.execute(f"UPDATE products SET {set_clause} WHERE id = ?", params)
            conn.commit()
    except Exception as exc:
        if "UNIQUE constraint failed" in str(exc):
            raise ApiError(409, "SKU_DUPLICATE", f"SKU '{updates.get('sku')}' already exists", details=[{"sku": updates.get("sku")}])
        raise

    return get_product(db_path, product_id)
