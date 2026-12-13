import { useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { fetchProducts, createOrder } from '../api';
import type { Product, CustomerType } from '../types';
import { centsToYuan } from '../utils';

interface CartItem {
  product: Product;
  quantity: number;
}

const DEBOUNCE_MS = 300;

export default function CreateOrder() {
  const navigate = useNavigate();
  const [products, setProducts] = useState<Product[]>([]);
  const [search, setSearch] = useState('');
  const [searchLoading, setSearchLoading] = useState(true);
  const [searchError, setSearchError] = useState<string | null>(null);
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const abortRef = useRef<AbortController | null>(null);
  const debounceTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const [retryTick, setRetryTick] = useState(0);

  // form
  const [customerName, setCustomerName] = useState('');
  const [customerType, setCustomerType] = useState<CustomerType>('regular');
  const [cart, setCart] = useState<CartItem[]>([]);

  // search products to add to cart (debounced, with abort of stale requests)
  useEffect(() => {
    if (debounceTimer.current) clearTimeout(debounceTimer.current);
    if (abortRef.current) abortRef.current.abort();

    debounceTimer.current = setTimeout(() => {
      const controller = new AbortController();
      abortRef.current = controller;
      setSearchLoading(true);
      setSearchError(null);
      fetchProducts(
        { page: 1, page_size: 10, search: search || undefined },
        controller.signal,
      )
        .then((d) => {
          if (!controller.signal.aborted) setProducts(d.items);
        })
        .catch((err: Error) => {
          if (err.name !== 'AbortError' && !controller.signal.aborted) {
            setSearchError(err.message);
          }
        })
        .finally(() => {
          if (!controller.signal.aborted) setSearchLoading(false);
        });
    }, DEBOUNCE_MS);

    return () => {
      if (debounceTimer.current) clearTimeout(debounceTimer.current);
      if (abortRef.current) abortRef.current.abort();
    };
  }, [search, retryTick]);

  function retrySearch() {
    setRetryTick((n) => n + 1);
  }

  function addToCart(product: Product) {
    setCart((prev) => {
      const existing = prev.find((c) => c.product.id === product.id);
      if (existing) {
        return prev.map((c) =>
          c.product.id === product.id ? { ...c, quantity: c.quantity + 1 } : c,
        );
      }
      return [...prev, { product, quantity: 1 }];
    });
  }

  function updateQuantity(productId: number, qty: number) {
    if (qty <= 0) {
      setCart((prev) => prev.filter((c) => c.product.id !== productId));
      return;
    }
    setCart((prev) =>
      prev.map((c) => (c.product.id === productId ? { ...c, quantity: qty } : c)),
    );
  }

  function removeFromCart(productId: number) {
    setCart((prev) => prev.filter((c) => c.product.id !== productId));
  }

  // Compute subtotal from cart (integer cents, no float)
  const subtotalCents = cart.reduce((sum, c) => sum + c.product.price_cents * c.quantity, 0);
  const displayDiscount = customerType === 'vip' && subtotalCents >= 20000
    ? Math.floor((subtotalCents + 5) / 10)
    : 0;
  const displayTotal = subtotalCents - displayDiscount;

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!customerName.trim()) {
      setSubmitError('Customer name is required');
      return;
    }
    if (cart.length === 0) {
      setSubmitError('Please add at least one item');
      return;
    }

    setSubmitting(true);
    setSubmitError(null);

    createOrder({
      customer_name: customerName.trim(),
      customer_type: customerType,
      items: cart.map((c) => ({ product_id: c.product.id, quantity: c.quantity })),
    })
      .then((order) => navigate(`/orders/${order.id}`))
      .catch((err: Error) => setSubmitError(err.message))
      .finally(() => setSubmitting(false));
  }

  return (
    <div className="card" style={{ maxWidth: 800 }}>
      <h2>Create Order</h2>
      {submitError && <div className="alert alert-error">{submitError}</div>}

      <form onSubmit={handleSubmit}>
        <div className="form-group">
          <label>Customer Name</label>
          <input type="text" value={customerName} onChange={(e) => setCustomerName(e.target.value)} required />
        </div>
        <div className="form-group">
          <label>Customer Type</label>
          <select value={customerType} onChange={(e) => setCustomerType(e.target.value as CustomerType)}>
            <option value="regular">Regular</option>
            <option value="vip">VIP</option>
          </select>
        </div>

        <h3 style={{ marginTop: 16, marginBottom: 8 }}>Search Products</h3>
        <div className="form-group">
          <input
            type="text"
            placeholder="Search by name or SKU..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </div>

        {searchError ? (
          <div className="alert alert-error">
            <span>Search failed: {searchError}</span>
            <button className="btn btn-sm btn-primary" onClick={retrySearch} style={{ marginLeft: 12 }}>
              Retry
            </button>
          </div>
        ) : searchLoading ? (
          <div className="loading">Searching...</div>
        ) : (
          <table style={{ marginBottom: 16 }}>
            <thead>
              <tr><th>SKU</th><th>Name</th><th>Price</th><th>Stock</th><th></th></tr>
            </thead>
            <tbody>
              {products.length === 0 ? (
                <tr><td colSpan={5} className="empty">No products found</td></tr>
              ) : (
                products.map((p) => (
                  <tr key={p.id}>
                    <td>{p.sku}</td>
                    <td>{p.name}</td>
                    <td>&yen;{centsToYuan(p.price_cents)}</td>
                    <td className={p.stock === 0 ? 'stock-out' : p.stock <= 5 ? 'stock-low' : ''}>
                      {p.stock}
                    </td>
                    <td>
                      <button
                        type="button"
                        className="btn btn-sm btn-primary"
                        onClick={() => addToCart(p)}
                        disabled={p.stock === 0}
                      >
                        Add
                      </button>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        )}

        <h3 style={{ marginBottom: 8 }}>Cart ({cart.length} items)</h3>
        {cart.length === 0 ? (
          <div className="empty">No items in cart</div>
        ) : (
          <table>
            <thead>
              <tr><th>Product</th><th>Unit Price</th><th>Qty</th><th>Subtotal</th><th></th></tr>
            </thead>
            <tbody>
              {cart.map((c) => (
                <tr key={c.product.id}>
                  <td>{c.product.name}</td>
                  <td>&yen;{centsToYuan(c.product.price_cents)}</td>
                  <td>
                    <input
                      type="number"
                      min={1}
                      max={c.product.stock}
                      value={c.quantity}
                      onChange={(e) => updateQuantity(c.product.id, parseInt(e.target.value, 10) || 1)}
                      style={{ width: 80 }}
                    />
                  </td>
                  <td>&yen;{centsToYuan(c.product.price_cents * c.quantity)}</td>
                  <td>
                    <button type="button" className="btn btn-sm btn-danger" onClick={() => removeFromCart(c.product.id)}>
                      Remove
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}

        {cart.length > 0 && (
          <div style={{ marginTop: 16, textAlign: 'right' }}>
            <p>Subtotal: &yen;{centsToYuan(subtotalCents)}</p>
            <p>Discount: &yen;{centsToYuan(displayDiscount)}</p>
            <p style={{ fontWeight: 700 }}>Total: &yen;{centsToYuan(displayTotal)}</p>
            <p style={{ fontSize: 12, color: '#666' }}>(Final amounts determined by server)</p>
          </div>
        )}

        <div className="actions" style={{ marginTop: 16 }}>
          <button type="submit" className="btn btn-primary" disabled={submitting || cart.length === 0}>
            {submitting ? 'Creating...' : 'Create Order'}
          </button>
          <button type="button" className="btn" onClick={() => navigate('/orders')} disabled={submitting}>
            Cancel
          </button>
        </div>
      </form>
    </div>
  );
}
