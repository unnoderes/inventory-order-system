"""Pydantic schemas (request/response models) with server-side validation."""
from datetime import datetime
from enum import Enum
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


class CustomerType(str, Enum):
    REGULAR = "regular"
    VIP = "vip"


class OrderStatus(str, Enum):
    PENDING = "pending"
    PAID = "paid"
    SHIPPED = "shipped"
    CANCELLED = "cancelled"


class StockStatus(str, Enum):
    """Server-defined stock buckets for product list filtering.

    - out_of_stock: stock == 0
    - low_stock:    1 <= stock <= 5
    - normal:       stock > 5
    """
    OUT_OF_STOCK = "out_of_stock"
    LOW_STOCK = "low_stock"
    NORMAL = "normal"


# ---------- Product ----------

MAX_NAME_LEN = 100


class ProductCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    sku: str = Field(..., min_length=1, max_length=64)
    name: str = Field(..., min_length=1, max_length=MAX_NAME_LEN)
    category: str = Field(..., min_length=1, max_length=64)
    price_cents: int = Field(..., gt=0)
    stock: int = Field(..., ge=0)

    @field_validator("sku", "name", "category")
    @classmethod
    def not_empty_after_strip(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("must not be empty or whitespace-only")
        return v.strip()


class ProductUpdate(BaseModel):
    """All fields optional; at least one must be provided (checked in route)."""
    model_config = ConfigDict(str_strip_whitespace=True)

    sku: Optional[str] = Field(None, min_length=1, max_length=64)
    name: Optional[str] = Field(None, min_length=1, max_length=MAX_NAME_LEN)
    category: Optional[str] = Field(None, min_length=1, max_length=64)
    price_cents: Optional[int] = Field(None, gt=0)
    stock: Optional[int] = Field(None, ge=0)

    @field_validator("sku", "name", "category")
    @classmethod
    def not_empty_after_strip(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        if not v.strip():
            raise ValueError("must not be empty or whitespace-only")
        return v.strip()


class ProductOut(BaseModel):
    id: int
    sku: str
    name: str
    category: str
    price_cents: int
    stock: int
    stock_status: StockStatus
    created_at: str
    updated_at: str


class PaginatedProducts(BaseModel):
    items: List[ProductOut]
    total: int
    page: int
    page_size: int
    total_pages: int


# ---------- Order ----------

class OrderItemCreate(BaseModel):
    product_id: int = Field(..., gt=0)
    quantity: int = Field(..., gt=0)


class OrderCreate(BaseModel):
    customer_name: str = Field(..., min_length=1, max_length=100)
    customer_type: CustomerType
    items: List[OrderItemCreate] = Field(..., min_length=1)

    @field_validator("customer_name")
    @classmethod
    def not_empty_after_strip(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("must not be empty or whitespace-only")
        return v.strip()


class OrderItemOut(BaseModel):
    product_id: int
    quantity: int
    product_name_snapshot: str
    unit_price_cents_snapshot: int
    subtotal_cents: int


class OrderOut(BaseModel):
    id: int
    customer_name: str
    customer_type: CustomerType
    items: List[OrderItemOut]
    subtotal_cents: int
    discount_cents: int
    total_cents: int
    status: OrderStatus
    created_at: str
    updated_at: str


class PaginatedOrders(BaseModel):
    items: List[OrderOut]
    total: int
    page: int
    page_size: int
    total_pages: int


class PaginationParams(BaseModel):
    page: int = Field(1, ge=1)
    page_size: int = Field(20, ge=1, le=100)
