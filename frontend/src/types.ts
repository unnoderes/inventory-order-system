// ---------- API types ----------

export type CustomerType = 'regular' | 'vip';
export type OrderStatus = 'pending' | 'paid' | 'shipped' | 'cancelled';
export type StockStatus = 'out_of_stock' | 'low_stock' | 'normal';

export interface Product {
  id: number;
  sku: string;
  name: string;
  category: string;
  price_cents: number;
  stock: number;
  stock_status: StockStatus;
  created_at: string;
  updated_at: string;
}

export interface OrderItem {
  product_id: number;
  quantity: number;
  product_name_snapshot: string;
  unit_price_cents_snapshot: number;
  subtotal_cents: number;
}

export interface Order {
  id: number;
  customer_name: string;
  customer_type: CustomerType;
  items: OrderItem[];
  subtotal_cents: number;
  discount_cents: number;
  total_cents: number;
  status: OrderStatus;
  created_at: string;
  updated_at: string;
}

export interface Paginated<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface ApiError {
  error: {
    code: string;
    message: string;
    details: any[];
  };
}

// ---------- Request types ----------

export interface ProductCreateRequest {
  sku: string;
  name: string;
  category: string;
  price_cents: number;
  stock: number;
}

export interface ProductUpdateRequest {
  sku?: string;
  name?: string;
  category?: string;
  price_cents?: number;
  stock?: number;
}

export interface OrderItemRequest {
  product_id: number;
  quantity: number;
}

export interface OrderCreateRequest {
  customer_name: string;
  customer_type: CustomerType;
  items: OrderItemRequest[];
}
