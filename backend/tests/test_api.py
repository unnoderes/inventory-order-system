"""Backend tests covering product validation, stock deduction, discounts, status transitions."""
import os
import tempfile
import threading
import time

import pytest
from fastapi.testclient import TestClient

from app.main import create_app


@pytest.fixture
def client():
    """Fresh app with a temp DB for each test."""
    tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
    tmp.close()
    db_path = tmp.name
    app = create_app(db_path=db_path)
    with TestClient(app) as c:
        yield c
    os.unlink(db_path)


# ---------- health ----------

def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


# ---------- product CRUD + validation ----------

def test_create_product_valid(client):
    r = client.post("/api/products", json={
        "sku": "SKU-001", "name": "Widget", "category": "Electronics",
        "price_cents": 1500, "stock": 10,
    })
    assert r.status_code == 201
    data = r.json()
    assert data["sku"] == "SKU-001"
    assert data["price_cents"] == 1500
    assert data["stock"] == 10
    assert data["stock_status"] == "normal"


def test_create_product_duplicate_sku(client):
    client.post("/api/products", json={
        "sku": "DUP", "name": "A", "category": "Cat", "price_cents": 100, "stock": 5,
    })
    r = client.post("/api/products", json={
        "sku": "DUP", "name": "B", "category": "Cat", "price_cents": 200, "stock": 3,
    })
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "SKU_DUPLICATE"


def test_create_product_invalid_price(client):
    r = client.post("/api/products", json={
        "sku": "X", "name": "X", "category": "C", "price_cents": 0, "stock": 1,
    })
    assert r.status_code == 422


def test_create_product_negative_stock(client):
    r = client.post("/api/products", json={
        "sku": "X", "name": "X", "category": "C", "price_cents": 100, "stock": -1,
    })
    assert r.status_code == 422


def test_create_product_empty_name(client):
    r = client.post("/api/products", json={
        "sku": "X", "name": "", "category": "C", "price_cents": 100, "stock": 1,
    })
    assert r.status_code == 422


def test_create_product_name_too_long(client):
    r = client.post("/api/products", json={
        "sku": "X", "name": "A" * 101, "category": "C", "price_cents": 100, "stock": 1,
    })
    assert r.status_code == 422


def test_create_product_whitespace_only_name(client):
    r = client.post("/api/products", json={
        "sku": "X", "name": "   ", "category": "C", "price_cents": 100, "stock": 1,
    })
    assert r.status_code == 422


def test_get_product_not_found(client):
    r = client.get("/api/products/99999")
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "PRODUCT_NOT_FOUND"


def test_update_product(client):
    # Create
    r = client.post("/api/products", json={
        "sku": "UPD", "name": "Old", "category": "Cat", "price_cents": 100, "stock": 5,
    })
    pid = r.json()["id"]

    # Update name and price
    r = client.patch(f"/api/products/{pid}", json={"name": "New", "price_cents": 200})
    assert r.status_code == 200
    assert r.json()["name"] == "New"
    assert r.json()["price_cents"] == 200
    # stock unchanged
    assert r.json()["stock"] == 5


def test_update_product_duplicate_sku(client):
    client.post("/api/products", json={
        "sku": "AAA", "name": "A", "category": "C", "price_cents": 100, "stock": 5,
    })
    r2 = client.post("/api/products", json={
        "sku": "BBB", "name": "B", "category": "C", "price_cents": 100, "stock": 5,
    })
    pid2 = r2.json()["id"]

    r = client.patch(f"/api/products/{pid2}", json={"sku": "AAA"})
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "SKU_DUPLICATE"


def test_update_product_no_fields(client):
    r = client.post("/api/products", json={
        "sku": "NF", "name": "NF", "category": "C", "price_cents": 100, "stock": 5,
    })
    pid = r.json()["id"]
    r = client.patch(f"/api/products/{pid}", json={})
    assert r.status_code == 400
    assert r.json()["error"]["code"] == "NO_FIELDS_TO_UPDATE"


# ---------- product list pagination + filters ----------

def test_product_list_pagination(client):
    for i in range(25):
        client.post("/api/products", json={
            "sku": f"P{i:03d}", "name": f"Product {i}", "category": "Cat",
            "price_cents": 100 + i, "stock": 10,
        })

    r = client.get("/api/products?page=1&page_size=10")
    data = r.json()
    assert data["total"] == 25
    assert data["page"] == 1
    assert data["page_size"] == 10
    assert data["total_pages"] == 3
    assert len(data["items"]) == 10

    r = client.get("/api/products?page=3&page_size=10")
    data = r.json()
    assert len(data["items"]) == 5


def test_product_search(client):
    client.post("/api/products", json={
        "sku": "SEARCH-1", "name": "Alpha Widget", "category": "Cat", "price_cents": 100, "stock": 5,
    })
    client.post("/api/products", json={
        "sku": "SEARCH-2", "name": "Beta Gadget", "category": "Cat", "price_cents": 200, "stock": 5,
    })

    r = client.get("/api/products?search=Alpha")
    assert r.json()["total"] == 1

    r = client.get("/api/products?search=SEARCH")
    assert r.json()["total"] == 2


def test_product_filter_by_category(client):
    client.post("/api/products", json={
        "sku": "CAT-1", "name": "A", "category": "Electronics", "price_cents": 100, "stock": 5,
    })
    client.post("/api/products", json={
        "sku": "CAT-2", "name": "B", "category": "Fashion", "price_cents": 200, "stock": 5,
    })

    r = client.get("/api/products?category=Electronics")
    assert r.json()["total"] == 1


def test_product_filter_stock_status(client):
    client.post("/api/products", json={
        "sku": "STK-1", "name": "A", "category": "C", "price_cents": 100, "stock": 0,
    })
    client.post("/api/products", json={
        "sku": "STK-2", "name": "B", "category": "C", "price_cents": 100, "stock": 3,
    })
    client.post("/api/products", json={
        "sku": "STK-3", "name": "C", "category": "C", "price_cents": 100, "stock": 50,
    })

    r = client.get("/api/products?stock_status=out_of_stock")
    assert r.json()["total"] == 1

    r = client.get("/api/products?stock_status=low_stock")
    assert r.json()["total"] == 1

    r = client.get("/api/products?stock_status=normal")
    assert r.json()["total"] == 1


def test_product_filter_stock_status_invalid(client):
    """Invalid stock_status values must return 422 with a stable error code."""
    r = client.get("/api/products?stock_status=garbage")
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "INVALID_STOCK_STATUS"

    r = client.get("/api/products?stock_status=out")
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "INVALID_STOCK_STATUS"

    r = client.get("/api/products?stock_status=low")
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "INVALID_STOCK_STATUS"


def test_product_search_wildcard_escaping(client):
    """Search must treat % and _ as literal characters, not LIKE wildcards."""
    # Product with literal % and _ in the name/SKU
    client.post("/api/products", json={
        "sku": "PCT_1", "name": "50% Off Widget", "category": "Cat", "price_cents": 100, "stock": 5,
    })
    # Product with normal name
    client.post("/api/products", json={
        "sku": "NORM-1", "name": "Regular Widget", "category": "Cat", "price_cents": 200, "stock": 5,
    })

    # Search for "%" should only match the product with literal %
    r = client.get("/api/products?search=%25")  # URL-encoded %
    data = r.json()
    assert data["total"] == 1
    assert data["items"][0]["sku"] == "PCT_1"

    # Search for "_" should only match the product with literal _
    r = client.get("/api/products?search=_")
    data = r.json()
    assert data["total"] == 1
    assert data["items"][0]["sku"] == "PCT_1"


# ---------- order creation + stock deduction ----------

def _create_product(client, sku="P", stock=100, price=1000):
    r = client.post("/api/products", json={
        "sku": sku, "name": f"Product {sku}", "category": "Cat",
        "price_cents": price, "stock": stock,
    })
    return r.json()


def test_create_order_basic(client):
    p = _create_product(client, "ORD-1", stock=50, price=2000)
    r = client.post("/api/orders", json={
        "customer_name": "Alice", "customer_type": "regular",
        "items": [{"product_id": p["id"], "quantity": 3}],
    })
    assert r.status_code == 201
    data = r.json()
    assert data["status"] == "pending"
    assert data["subtotal_cents"] == 6000
    assert data["discount_cents"] == 0  # regular customer
    assert data["total_cents"] == 6000

    # Stock decremented
    p2 = client.get(f"/api/products/{p['id']}").json()
    assert p2["stock"] == 47


def test_create_order_empty_items(client):
    p = _create_product(client, "ORD-EMPTY")
    r = client.post("/api/orders", json={
        "customer_name": "Alice", "customer_type": "regular", "items": [],
    })
    assert r.status_code == 422


def test_create_order_zero_quantity(client):
    p = _create_product(client, "ORD-ZQ")
    r = client.post("/api/orders", json={
        "customer_name": "Alice", "customer_type": "regular",
        "items": [{"product_id": p["id"], "quantity": 0}],
    })
    assert r.status_code == 422


def test_create_order_insufficient_stock(client):
    p = _create_product(client, "ORD-INS", stock=2, price=500)
    r = client.post("/api/orders", json={
        "customer_name": "Alice", "customer_type": "regular",
        "items": [{"product_id": p["id"], "quantity": 5}],
    })
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "INSUFFICIENT_STOCK"

    # Stock unchanged
    p2 = client.get(f"/api/products/{p['id']}").json()
    assert p2["stock"] == 2


def test_create_order_partial_insufficient_stock(client):
    """Two items: first has enough, second doesn't. Entire order must fail."""
    p1 = _create_product(client, "ORD-P1", stock=10, price=1000)
    p2 = _create_product(client, "ORD-P2", stock=1, price=2000)

    r = client.post("/api/orders", json={
        "customer_name": "Alice", "customer_type": "regular",
        "items": [
            {"product_id": p1["id"], "quantity": 3},
            {"product_id": p2["id"], "quantity": 5},  # insufficient
        ],
    })
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "INSUFFICIENT_STOCK"

    # Neither product's stock should have changed
    assert client.get(f"/api/products/{p1['id']}").json()["stock"] == 10
    assert client.get(f"/api/products/{p2['id']}").json()["stock"] == 1


def test_create_order_merge_duplicate_products(client):
    """Same product appearing in multiple lines should be merged before stock check."""
    p = _create_product(client, "ORD-MRG", stock=5, price=1000)
    r = client.post("/api/orders", json={
        "customer_name": "Alice", "customer_type": "regular",
        "items": [
            {"product_id": p["id"], "quantity": 3},
            {"product_id": p["id"], "quantity": 3},  # merged to 6 > stock 5
        ],
    })
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "INSUFFICIENT_STOCK"


def test_create_order_merge_duplicate_success(client):
    p = _create_product(client, "ORD-MRG2", stock=10, price=1000)
    r = client.post("/api/orders", json={
        "customer_name": "Alice", "customer_type": "regular",
        "items": [
            {"product_id": p["id"], "quantity": 3},
            {"product_id": p["id"], "quantity": 4},
        ],
    })
    assert r.status_code == 201
    data = r.json()
    assert data["subtotal_cents"] == 7000  # 7 * 1000
    assert client.get(f"/api/products/{p['id']}").json()["stock"] == 3


def test_create_order_product_not_found(client):
    r = client.post("/api/orders", json={
        "customer_name": "Alice", "customer_type": "regular",
        "items": [{"product_id": 99999, "quantity": 1}],
    })
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "PRODUCT_NOT_FOUND"


# ---------- VIP discount ----------

def test_vip_discount_below_threshold(client):
    p = _create_product(client, "VIP-1", stock=100, price=1000)
    r = client.post("/api/orders", json={
        "customer_name": "VIP Bob", "customer_type": "vip",
        "items": [{"product_id": p["id"], "quantity": 19}],  # subtotal 19000 < 20000
    })
    data = r.json()
    assert data["subtotal_cents"] == 19000
    assert data["discount_cents"] == 0
    assert data["total_cents"] == 19000


def test_vip_discount_at_threshold(client):
    p = _create_product(client, "VIP-2", stock=100, price=1000)
    r = client.post("/api/orders", json={
        "customer_name": "VIP Carol", "customer_type": "vip",
        "items": [{"product_id": p["id"], "quantity": 20}],  # subtotal 20000
    })
    data = r.json()
    assert data["subtotal_cents"] == 20000
    # (20000 + 5) // 10 = 2000
    assert data["discount_cents"] == 2000
    assert data["total_cents"] == 18000


def test_vip_discount_rounding(client):
    """Test rounding: (subtotal + 5) // 10.
    e.g. subtotal=20003 -> (20003+5)//10 = 2000 (not 2000.3).
    """
    p = _create_product(client, "VIP-3", stock=25000, price=1)  # price=1 cent, enough stock
    r = client.post("/api/orders", json={
        "customer_name": "VIP Dave", "customer_type": "vip",
        "items": [{"product_id": p["id"], "quantity": 20003}],  # subtotal = 20003
    })
    data = r.json()
    assert data["subtotal_cents"] == 20003
    assert data["discount_cents"] == (20003 + 5) // 10  # = 2000
    assert data["total_cents"] == 20003 - 2000


def test_regular_no_discount(client):
    p = _create_product(client, "REG-1", stock=100, price=1000)
    r = client.post("/api/orders", json={
        "customer_name": "Regular Eve", "customer_type": "regular",
        "items": [{"product_id": p["id"], "quantity": 30}],  # subtotal 30000 >= 20000 but regular
    })
    data = r.json()
    assert data["discount_cents"] == 0
    assert data["total_cents"] == 30000


# ---------- status transitions ----------

def test_order_transition_pending_to_paid(client):
    p = _create_product(client, "TR-1", stock=10, price=1000)
    order = client.post("/api/orders", json={
        "customer_name": "Alice", "customer_type": "regular",
        "items": [{"product_id": p["id"], "quantity": 1}],
    }).json()

    r = client.post(f"/api/orders/{order['id']}/pay")
    assert r.status_code == 200
    assert r.json()["status"] == "paid"


def test_order_transition_paid_to_shipped(client):
    p = _create_product(client, "TR-2", stock=10, price=1000)
    order = client.post("/api/orders", json={
        "customer_name": "Alice", "customer_type": "regular",
        "items": [{"product_id": p["id"], "quantity": 1}],
    }).json()

    client.post(f"/api/orders/{order['id']}/pay")
    r = client.post(f"/api/orders/{order['id']}/ship")
    assert r.status_code == 200
    assert r.json()["status"] == "shipped"


def test_order_transition_pending_to_cancelled(client):
    p = _create_product(client, "TR-3", stock=10, price=1000)
    order = client.post("/api/orders", json={
        "customer_name": "Alice", "customer_type": "regular",
        "items": [{"product_id": p["id"], "quantity": 3}],
    }).json()

    assert client.get(f"/api/products/{p['id']}").json()["stock"] == 7

    r = client.post(f"/api/orders/{order['id']}/cancel")
    assert r.status_code == 200
    assert r.json()["status"] == "cancelled"

    # Stock restored
    assert client.get(f"/api/products/{p['id']}").json()["stock"] == 10


def test_order_cancel_only_once(client):
    p = _create_product(client, "TR-4", stock=10, price=1000)
    order = client.post("/api/orders", json={
        "customer_name": "Alice", "customer_type": "regular",
        "items": [{"product_id": p["id"], "quantity": 5}],
    }).json()

    client.post(f"/api/orders/{order['id']}/cancel")
    # Try to cancel again (already cancelled)
    r = client.post(f"/api/orders/{order['id']}/cancel")
    assert r.status_code == 409  # invalid transition from cancelled


def test_order_invalid_transition_pending_to_shipped(client):
    p = _create_product(client, "TR-5", stock=10, price=1000)
    order = client.post("/api/orders", json={
        "customer_name": "Alice", "customer_type": "regular",
        "items": [{"product_id": p["id"], "quantity": 1}],
    }).json()

    r = client.post(f"/api/orders/{order['id']}/ship")
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "INVALID_STATUS_TRANSITION"


def test_order_invalid_transition_paid_to_cancelled(client):
    p = _create_product(client, "TR-6", stock=10, price=1000)
    order = client.post("/api/orders", json={
        "customer_name": "Alice", "customer_type": "regular",
        "items": [{"product_id": p["id"], "quantity": 1}],
    }).json()

    client.post(f"/api/orders/{order['id']}/pay")
    r = client.post(f"/api/orders/{order['id']}/cancel")
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "INVALID_STATUS_TRANSITION"

    # Stock should NOT have been restored
    assert client.get(f"/api/products/{p['id']}").json()["stock"] == 9


def test_order_not_found(client):
    r = client.post("/api/orders/99999/pay")
    assert r.status_code == 404


# ---------- order list ----------

def test_order_list_pagination(client):
    p = _create_product(client, "OL-1", stock=100, price=500)
    for i in range(5):
        client.post("/api/orders", json={
            "customer_name": f"Customer {i}", "customer_type": "regular",
            "items": [{"product_id": p["id"], "quantity": 1}],
        })

    r = client.get("/api/orders?page=1&page_size=2")
    data = r.json()
    assert data["total"] == 5
    assert data["page"] == 1
    assert data["total_pages"] == 3
    assert len(data["items"]) == 2


def test_order_list_filter_by_status(client):
    p = _create_product(client, "OL-2", stock=100, price=500)
    o1 = client.post("/api/orders", json={
        "customer_name": "A", "customer_type": "regular",
        "items": [{"product_id": p["id"], "quantity": 1}],
    }).json()
    client.post(f"/api/orders/{o1['id']}/pay")

    r = client.get("/api/orders?status=pending")
    assert r.json()["total"] == 0

    r = client.get("/api/orders?status=paid")
    assert r.json()["total"] == 1


# ---------- snapshots not affected by product edits ----------

def test_order_snapshot_not_affected_by_product_edit(client):
    p = _create_product(client, "SNAP-1", stock=10, price=5000)
    order = client.post("/api/orders", json={
        "customer_name": "Alice", "customer_type": "regular",
        "items": [{"product_id": p["id"], "quantity": 2}],
    }).json()

    # Edit product name and price
    client.patch(f"/api/products/{p['id']}", json={"name": "Renamed", "price_cents": 9999})

    # Order items should still have old snapshot
    r = client.get(f"/api/orders/{order['id']}")
    items = r.json()["items"]
    assert items[0]["product_name_snapshot"] == "Product SNAP-1"
    assert items[0]["unit_price_cents_snapshot"] == 5000
    assert items[0]["subtotal_cents"] == 10000


# ---------- concurrent stock deduction ----------

def test_concurrent_stock_deduction(client):
    """Two threads race to buy the last unit; only one should succeed."""
    p = _create_product(client, "CONC-1", stock=1, price=1000)
    results = []

    def buy():
        r = client.post("/api/orders", json={
            "customer_name": "Racer", "customer_type": "regular",
            "items": [{"product_id": p["id"], "quantity": 1}],
        })
        results.append(r.status_code)

    t1 = threading.Thread(target=buy)
    t2 = threading.Thread(target=buy)
    t1.start()
    t2.start()
    t1.join()
    t2.join()

    success = results.count(201)
    fail = results.count(409)
    assert success == 1, f"Expected exactly 1 success, got {results}"
    assert fail == 1

    # Final stock should be 0
    assert client.get(f"/api/products/{p['id']}").json()["stock"] == 0
