import { useCallback, useEffect, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { fetchProduct, createProduct, updateProduct } from '../api';

import { parseYuanToCents, parseStock } from '../utils';

export default function ProductForm() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const isEdit = Boolean(id);

  const [loading, setLoading] = useState(isEdit);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});

  // form fields
  const [sku, setSku] = useState('');
  const [name, setName] = useState('');
  const [category, setCategory] = useState('');
  const [priceYuan, setPriceYuan] = useState('');
  const [stock, setStock] = useState('');

  const loadProduct = useCallback(() => {
    if (!id) return;
    setLoading(true);
    fetchProduct(Number(id))
      .then((p) => {
        setSku(p.sku);
        setName(p.name);
        setCategory(p.category);
        // Convert cents to yuan string for display
        setPriceYuan((p.price_cents / 100).toFixed(2));
        setStock(String(p.stock));
      })
      .catch((e: Error) => setError(e.message))
      .finally(() => setLoading(false));
  }, [id]);

  useEffect(() => { loadProduct(); }, [loadProduct]);

  function validate(): boolean {
    const errors: Record<string, string> = {};
    if (!sku.trim()) errors.sku = 'SKU is required';
    if (!name.trim()) errors.name = 'Name is required';
    else if (name.length > 100) errors.name = 'Name must be 100 characters or less';
    if (!category.trim()) errors.category = 'Category is required';

    const priceCents = parseYuanToCents(priceYuan);
    if (priceCents === null || priceCents <= 0) {
      errors.price = 'Price must be a positive number with at most 2 decimal places';
    }
    const stockNum = parseStock(stock);
    if (stockNum === null || stockNum < 0) {
      errors.stock = 'Stock must be a whole number (0 or greater)';
    }

    setFieldErrors(errors);
    return Object.keys(errors).length === 0;
  }

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!validate()) return;
    setSaving(true);
    setError(null);

    const priceCents = parseYuanToCents(priceYuan)!;
    const stockNum = parseStock(stock)!;
    const data = {
      sku: sku.trim(),
      name: name.trim(),
      category: category.trim(),
      price_cents: priceCents,
      stock: stockNum,
    };

    const promise = isEdit
      ? updateProduct(Number(id), data)
      : createProduct(data);

    promise
      .then(() => navigate('/products'))
      .catch((err: Error & { code?: string }) => setError(err.message))
      .finally(() => setSaving(false));
  }

  if (loading) return <div className="loading">Loading...</div>;

  return (
    <div className="card" style={{ maxWidth: 600 }}>
      <h2>{isEdit ? 'Edit Product' : 'New Product'}</h2>
      {error && <div className="alert alert-error">{error}</div>}
      <form onSubmit={handleSubmit}>
        <div className="form-group">
          <label>SKU</label>
          <input type="text" value={sku} onChange={(e) => setSku(e.target.value)} />
          {fieldErrors.sku && <div className="error-text">{fieldErrors.sku}</div>}
        </div>
        <div className="form-group">
          <label>Name</label>
          <input type="text" value={name} onChange={(e) => setName(e.target.value)} maxLength={100} />
          {fieldErrors.name && <div className="error-text">{fieldErrors.name}</div>}
        </div>
        <div className="form-group">
          <label>Category</label>
          <input type="text" value={category} onChange={(e) => setCategory(e.target.value)} />
          {fieldErrors.category && <div className="error-text">{fieldErrors.category}</div>}
        </div>
        <div className="form-group">
          <label>Price (yuan)</label>
          <input type="text" inputMode="decimal" value={priceYuan} onChange={(e) => setPriceYuan(e.target.value)} placeholder="0.00" />
          {fieldErrors.price && <div className="error-text">{fieldErrors.price}</div>}
        </div>
        <div className="form-group">
          <label>Stock</label>
          <input type="text" inputMode="numeric" value={stock} onChange={(e) => setStock(e.target.value)} placeholder="0" />
          {fieldErrors.stock && <div className="error-text">{fieldErrors.stock}</div>}
        </div>
        <div className="actions">
          <button type="submit" className="btn btn-primary" disabled={saving}>
            {saving ? 'Saving...' : isEdit ? 'Update' : 'Create'}
          </button>
          <button type="button" className="btn" onClick={() => navigate('/products')} disabled={saving}>
            Cancel
          </button>
        </div>
      </form>
    </div>
  );
}
