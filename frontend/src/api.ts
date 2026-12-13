import type {
  Product,
  Order,
  Paginated,
  ProductCreateRequest,
  ProductUpdateRequest,
  OrderCreateRequest,
} from './types';

const BASE = '/api';

async function request<T>(url: string, opts?: RequestInit): Promise<T> {
  const res = await fetch(url, {
    headers: { 'Content-Type': 'application/json', ...opts?.headers },
    ...opts,
  });
  const data = await res.json();
  if (!res.ok) {
    const err = data as { error?: { code: string; message: string; details: any[] } };
    const msg = err.error?.message || `HTTP ${res.status}`;
    const code = err.error?.code || 'UNKNOWN';
    const details = err.error?.details || [];
    throw Object.assign(new Error(msg), { code, details });
  }
  return data as T;
}

// ---------- Products ----------

export function fetchProducts(
  params: {
    page?: number;
    page_size?: number;
    search?: string;
    category?: string;
    stock_status?: string;
  },
  signal?: AbortSignal,
): Promise<Paginated<Product>> {
  const qs = new URLSearchParams();
  if (params.page) qs.set('page', String(params.page));
  if (params.page_size) qs.set('page_size', String(params.page_size));
  if (params.search) qs.set('search', params.search);
  if (params.category) qs.set('category', params.category);
  if (params.stock_status) qs.set('stock_status', params.stock_status);
  return request<Paginated<Product>>(`${BASE}/products?${qs}`, { signal });
}

export function fetchProduct(id: number): Promise<Product> {
  return request<Product>(`${BASE}/products/${id}`);
}

export function createProduct(data: ProductCreateRequest): Promise<Product> {
  return request<Product>(`${BASE}/products`, {
    method: 'POST',
    body: JSON.stringify(data),
  });
}

export function updateProduct(id: number, data: ProductUpdateRequest): Promise<Product> {
  return request<Product>(`${BASE}/products/${id}`, {
    method: 'PATCH',
    body: JSON.stringify(data),
  });
}

// ---------- Orders ----------

export function fetchOrders(params: {
  page?: number;
  page_size?: number;
  status?: string;
}): Promise<Paginated<Order>> {
  const qs = new URLSearchParams();
  if (params.page) qs.set('page', String(params.page));
  if (params.page_size) qs.set('page_size', String(params.page_size));
  if (params.status) qs.set('status', params.status);
  return request<Paginated<Order>>(`${BASE}/orders?${qs}`);
}

export function fetchOrder(id: number): Promise<Order> {
  return request<Order>(`${BASE}/orders/${id}`);
}

export function createOrder(data: OrderCreateRequest): Promise<Order> {
  return request<Order>(`${BASE}/orders`, {
    method: 'POST',
    body: JSON.stringify(data),
  });
}

export function payOrder(id: number): Promise<Order> {
  return request<Order>(`${BASE}/orders/${id}/pay`, { method: 'POST' });
}

export function shipOrder(id: number): Promise<Order> {
  return request<Order>(`${BASE}/orders/${id}/ship`, { method: 'POST' });
}

export function cancelOrder(id: number): Promise<Order> {
  return request<Order>(`${BASE}/orders/${id}/cancel`, { method: 'POST' });
}
