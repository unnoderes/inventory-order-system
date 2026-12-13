"""FastAPI application factory + route registration."""
import os
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .db import DEFAULT_DB_PATH, create_db
from .errors import ApiError
from . import products as products_module
from . import orders as orders_module
from .schemas import (
    OrderCreate,
    OrderOut,
    OrderStatus,
    PaginatedOrders,
    PaginatedProducts,
    ProductCreate,
    ProductOut,
    ProductUpdate,
)

DB_PATH = os.environ.get("INVENTORY_DB_PATH", DEFAULT_DB_PATH)


@asynccontextmanager
async def lifespan(app: FastAPI):
    create_db(DB_PATH)
    yield


def create_app(db_path: Optional[str] = None) -> FastAPI:
    global DB_PATH
    if db_path:
        DB_PATH = db_path

    app = FastAPI(title="Inventory & Order System", version="1.0.0", lifespan=lifespan)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # ---------- unified error handler ----------
    @app.exception_handler(ApiError)
    async def api_error_handler(request: Request, exc: ApiError):
        return JSONResponse(
            status_code=exc.status_code,
            content={"error": {"code": exc.code, "message": exc.message, "details": exc.details}},
        )

    @app.exception_handler(Exception)
    async def generic_error_handler(request: Request, exc: Exception):
        return JSONResponse(
            status_code=500,
            content={"error": {"code": "INTERNAL_ERROR", "message": str(exc)}},
        )

    # ---------- health ----------
    @app.get("/health")
    def health():
        return {"status": "ok"}

    # ---------- products ----------
    @app.get("/api/products", response_model=PaginatedProducts)
    def list_products(
        page: int = 1,
        page_size: int = 20,
        search: Optional[str] = None,
        category: Optional[str] = None,
        stock_status: Optional[str] = None,
    ):
        page = max(1, page)
        page_size = max(1, min(100, page_size))
        return products_module.list_products(DB_PATH, page, page_size, search, category, stock_status)

    @app.get("/api/products/{product_id}", response_model=ProductOut)
    def get_product(product_id: int):
        return products_module.get_product(DB_PATH, product_id)

    @app.post("/api/products", response_model=ProductOut, status_code=201)
    def create_product(data: ProductCreate):
        return products_module.create_product(DB_PATH, data)

    @app.patch("/api/products/{product_id}", response_model=ProductOut)
    def update_product(product_id: int, data: ProductUpdate):
        return products_module.update_product(DB_PATH, product_id, data)

    # ---------- orders ----------
    @app.post("/api/orders", response_model=OrderOut, status_code=201)
    def create_order(data: OrderCreate):
        return orders_module.create_order(DB_PATH, data)

    @app.get("/api/orders", response_model=PaginatedOrders)
    def list_orders(
        page: int = 1,
        page_size: int = 20,
        status: Optional[str] = None,
    ):
        page = max(1, page)
        page_size = max(1, min(100, page_size))
        return orders_module.list_orders(DB_PATH, page, page_size, status)

    @app.get("/api/orders/{order_id}", response_model=OrderOut)
    def get_order(order_id: int):
        return orders_module.get_order(DB_PATH, order_id)

    @app.post("/api/orders/{order_id}/pay", response_model=OrderOut)
    def pay_order(order_id: int):
        return orders_module.transition_order(DB_PATH, order_id, OrderStatus.PAID)

    @app.post("/api/orders/{order_id}/ship", response_model=OrderOut)
    def ship_order(order_id: int):
        return orders_module.transition_order(DB_PATH, order_id, OrderStatus.SHIPPED)

    @app.post("/api/orders/{order_id}/cancel", response_model=OrderOut)
    def cancel_order(order_id: int):
        return orders_module.transition_order(DB_PATH, order_id, OrderStatus.CANCELLED)

    return app


app = create_app()
