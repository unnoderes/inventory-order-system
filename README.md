# Inventory & Order System

Full-stack inventory management and order processing system.
React + TypeScript + Vite frontend, Python FastAPI + SQLite backend.

## Quick Start

### Prerequisites
- Python 3.11+ (tested on 3.13.7)
- Node.js 18+ (tested on 22.12.0)

### 1. Install Backend Dependencies

```bash
cd backend
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt   # Windows
# source .venv/bin/activate && pip install -r requirements.txt  # Linux/Mac
```

### 2. Generate Seed Data

```bash
cd backend
.venv\Scripts\python seed.py   # Windows
# python seed.py               # Linux/Mac
```

This creates `backend/inventory.db` with 5000 deterministic products:
- SKU pattern: `SKU-{ELC|FSH|HOM}-{0001..5000}`
- 3 categories: Electronics, Fashion, Home
- ~5% out of stock (stock=0), ~10% low stock (stock 1-5), ~85% normal stock

### 3. Start Backend

```bash
cd backend
.venv\Scripts\python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Backend runs at http://127.0.0.1:8000

### 4. Start Frontend (development)

```bash
cd frontend
npm install
npm run dev
```

Frontend runs at http://localhost:5173, with API proxy to backend on port 8000.

### 5. Frontend Production Build

```bash
cd frontend
npm run build
```

### 6. Run Tests

```bash
cd backend
.venv\Scripts\python -m pytest tests/ -v
```

## Directory Structure

```
inventory-order-system/
├── backend/
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py          # FastAPI app factory + routes
│   │   ├── db.py            # SQLite schema + connection
│   │   ├── schemas.py       # Pydantic models
│   │   ├── business.py      # Discount calc, stock status, state machine
│   │   ├── errors.py        # Unified ApiError
│   │   ├── products.py      # Product CRUD logic
│   │   └── orders.py        # Order creation + transitions
│   ├── tests/
│   │   └── test_api.py      # 39 pytest tests
│   ├── seed.py              # Deterministic 5000-product seeder
│   ├── requirements.txt
│   └── inventory.db         # SQLite database (generated)
├── frontend/
│   ├── src/
│   │   ├── main.tsx
│   │   ├── App.tsx
│   │   ├── api.ts           # HTTP client
│   │   ├── types.ts         # TypeScript interfaces
│   │   ├── utils.ts         # centsToYuan formatter
│   │   ├── index.css
│   │   └── pages/
│   │       ├── ProductList.tsx
│   │       ├── ProductForm.tsx
│   │       ├── OrderList.tsx
│   │       ├── OrderDetail.tsx
│   │       └── CreateOrder.tsx
│   ├── package.json
│   ├── tsconfig.json
│   └── vite.config.ts
├── .gitignore
└── README.md
```

## Ports

| Service  | Port | URL                      |
|----------|------|--------------------------|
| Backend  | 8000 | http://127.0.0.1:8000    |
| Frontend | 5173 | http://localhost:5173    |

## API Endpoints

| Method | Path                      | Description              |
|--------|---------------------------|--------------------------|
| GET    | /health                   | Health check             |
| GET    | /api/products             | List products (paginated, filtered) |
| POST   | /api/products             | Create product           |
| GET    | /api/products/{id}        | Get product              |
| PATCH  | /api/products/{id}        | Update product           |
| POST   | /api/orders               | Create order             |
| GET    | /api/orders               | List orders (paginated)  |
| GET    | /api/orders/{id}          | Get order detail         |
| POST   | /api/orders/{id}/pay      | Transition pending->paid |
| POST   | /api/orders/{id}/ship     | Transition paid->shipped |
| POST   | /api/orders/{id}/cancel   | Transition pending->cancelled (restores stock) |

## Error Code Convention

All error responses follow this shape:

```json
{
  "error": {
    "code": "MACHINE_READABLE_CODE",
    "message": "Human readable message",
    "details": []
  }
}
```

| HTTP Status | Code                        | When                                  |
|-------------|-----------------------------|---------------------------------------|
| 400         | NO_FIELDS_TO_UPDATE         | PATCH with empty body                 |
| 404         | PRODUCT_NOT_FOUND           | Product ID doesn't exist              |
| 404         | ORDER_NOT_FOUND             | Order ID doesn't exist                |
| 409         | SKU_DUPLICATE               | SKU already exists                    |
| 409         | INSUFFICIENT_STOCK          | Not enough stock for order            |
| 409         | INVALID_STATUS_TRANSITION   | Illegal status change                 |
| 409         | STOCK_ALREADY_RESTORED      | Cancel called twice (defensive)       |
| 422         | (Pydantic validation)       | Request body fails schema validation  |
| 500         | INTERNAL_ERROR              | Unexpected server error               |

## Stock Status Definitions

| Status        | Condition       | Badge Color |
|---------------|-----------------|-------------|
| out_of_stock  | stock == 0      | Red         |
| low_stock     | 1 <= stock <= 5 | Orange      |
| normal        | stock > 5       | Green       |

Low stock threshold: **stock <= 5** (configurable in `business.py`).

## Business Rules

### Order Creation
- Items cannot be empty; each quantity must be > 0
- Duplicate product IDs in items are merged before stock check
- Atomic stock deduction: all items checked + decremented in one transaction
- If any item has insufficient stock, the entire order fails (no partial deduction)
- Concurrent requests use `BEGIN IMMEDIATE` to prevent overselling

### VIP Discount
- VIP customers with subtotal >= 20,000 cents get 10% discount
- Formula: `discount_cents = (subtotal_cents + 5) // 10`
- Regular customers: discount = 0
- `total_cents = subtotal_cents - discount_cents`

### Status Transitions
```
pending  -> paid       (POST /pay)
paid     -> shipped    (POST /ship)
pending  -> cancelled  (POST /cancel, restores stock once)
```

Any other transition returns 409 `INVALID_STATUS_TRANSITION`.

### Price Storage
- All prices stored as integer cents (no floats)
- Frontend displays as yuan with 2 decimal places via `centsToYuan()`
- No floating-point accumulation anywhere in the money path

## Test Coverage

39 backend tests covering:
- Product CRUD + validation (SKU uniqueness, price > 0, stock >= 0, name length)
- Product listing (pagination, search, category filter, stock status filter)
- Order creation (basic, empty items, zero quantity, insufficient stock, merge duplicates, product not found)
- VIP discount (below threshold, at threshold, rounding, regular customer no discount)
- Status transitions (all valid paths, all invalid paths, cancel stock restore, cancel only once)
- Order listing (pagination, status filter)
- Snapshot integrity (editing product doesn't affect existing order items)
- Concurrency (two threads racing for last unit: exactly one succeeds)

## Notes

- Database persists to disk (`backend/inventory.db`); data survives restarts
- Frontend uses Vite dev proxy (`/api` -> backend:8000) so no CORS issues in dev
- No `dangerouslySetInnerHTML` anywhere; all user input rendered as plain text
- Frontend never renders all 5000 products at once; paginated at 20 per page
- Server-side validation is authoritative; frontend validation is UX only
