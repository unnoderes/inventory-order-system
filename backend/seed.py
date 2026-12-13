"""Deterministic seed script: generates 5000 products with clear SKU rules.

SKU pattern: SKU-{category_prefix}-{4-digit zero-padded index}
  e.g. SKU-ELC-0001, SKU-FSH-0002, SKU-HOM-0003

Categories: Electronics (ELC), Fashion (FSH), Home (HOM)
- ~10% low stock (stock 1-5)
- ~5% out of stock (stock 0)
- ~85% normal stock (stock 6-200)
- Prices: random but deterministic (seeded PRNG), range 100-99999 cents

Usage:
    python seed.py [--db-path path]

Idempotent: running twice with the same seed produces identical data.
"""
import argparse
import random
from datetime import datetime, timezone

from app.db import create_db, connect

SEED = 42
TOTAL_PRODUCTS = 5000

CATEGORIES = [
    ("ELC", "Electronics"),
    ("FSH", "Fashion"),
    ("HOM", "Home"),
]


def generate_products(seed: int = SEED) -> list[dict]:
    rng = random.Random(seed)
    now = datetime.now(timezone.utc).isoformat()
    products = []

    for i in range(1, TOTAL_PRODUCTS + 1):
        cat_code, cat_name = CATEGORIES[i % len(CATEGORIES)]
        sku = f"SKU-{cat_code}-{i:04d}"
        name = f"{cat_name} Product {i}"
        price_cents = rng.randint(100, 99999)

        # Distribute stock levels
        r = rng.random()
        if r < 0.05:
            stock = 0  # out of stock
        elif r < 0.15:
            stock = rng.randint(1, 5)  # low stock
        else:
            stock = rng.randint(6, 200)  # normal

        products.append({
            "sku": sku,
            "name": name,
            "category": cat_name,
            "price_cents": price_cents,
            "stock": stock,
            "created_at": now,
            "updated_at": now,
        })

    return products


def seed_db(db_path: str):
    create_db(db_path)
    products = generate_products()

    with connect(db_path) as conn:
        # Clear existing data for idempotency
        conn.execute("DELETE FROM order_items")
        conn.execute("DELETE FROM orders")
        conn.execute("DELETE FROM products")

        conn.executemany(
            """INSERT INTO products (sku, name, category, price_cents, stock, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            [(p["sku"], p["name"], p["category"], p["price_cents"], p["stock"], p["created_at"], p["updated_at"]) for p in products],
        )
        conn.commit()

    print(f"Seeded {len(products)} products into {db_path}")
    # Print summary
    with connect(db_path) as conn:
        total = conn.execute("SELECT COUNT(*) FROM products").fetchone()[0]
        low = conn.execute("SELECT COUNT(*) FROM products WHERE stock > 0 AND stock <= 5").fetchone()[0]
        out = conn.execute("SELECT COUNT(*) FROM products WHERE stock = 0").fetchone()[0]
        print(f"  Total: {total}, Low stock (1-5): {low}, Out of stock (0): {out}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Seed inventory database")
    parser.add_argument("--db-path", default=None, help="SQLite DB path (default: inventory.db in backend dir)")
    args = parser.parse_args()

    if args.db_path is None:
        import os
        args.db_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "inventory.db")

    seed_db(args.db_path)
