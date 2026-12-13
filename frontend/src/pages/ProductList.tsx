import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { fetchProducts } from '../api';
import type { Product, Paginated } from '../types';
import { centsToYuan } from '../utils';

const STOCK_LABELS: Record<string, string> = {
  out_of_stock: 'Out of Stock',
  low_stock: 'Low Stock',
  normal: 'Normal',
};

export default function ProductList() {
  const [data, setData] = useState<Paginated<Product> | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // filters
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState('');
  const [category, setCategory] = useState('');
  const [stockStatus, setStockStatus] = useState('');
  const pageSize = 20;

  const load = useCallback(() => {
    setLoading(true);
    setError(null);
    fetchProducts({ page, page_size: pageSize, search: search || undefined, category: category || undefined, stock_status: stockStatus || undefined })
      .then(setData)
      .catch((e: Error) => setError(e.message))
      .finally(() => setLoading(false));
  }, [page, search, category, stockStatus]);

  useEffect(() => { load(); }, [load]);

  // Reset to page 1 when filters change
  useEffect(() => { setPage(1); }, [search, category, stockStatus]);

  if (loading) return <div className="loading">Loading products...</div>;
  if (error) return (
    <div>
      <div className="alert alert-error">{error}</div>
      <button className="btn btn-primary" onClick={load}>Retry</button>
    </div>
  );
  if (!data) return null;

  return (
    <div className="card">
      <div className="filters">
        <div className="form-group">
          <label>Search</label>
          <input
            type="text"
            placeholder="Name or SKU..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </div>
        <div className="form-group">
          <label>Category</label>
          <input
            type="text"
            placeholder="Category..."
            value={category}
            onChange={(e) => setCategory(e.target.value)}
          />
        </div>
        <div className="form-group">
          <label>Stock Status</label>
          <select value={stockStatus} onChange={(e) => setStockStatus(e.target.value)}>
            <option value="">All</option>
            <option value="out_of_stock">Out of Stock</option>
            <option value="low_stock">Low Stock</option>
            <option value="normal">Normal</option>
          </select>
        </div>
      </div>

      <table>
        <thead>
          <tr>
            <th>SKU</th>
            <th>Name</th>
            <th>Category</th>
            <th>Price</th>
            <th>Stock</th>
            <th>Status</th>
            <th>Actions</th>
          </tr>
        </thead>
        <tbody>
          {data.items.length === 0 ? (
            <tr><td colSpan={7} className="empty">No products found</td></tr>
          ) : (
            data.items.map((p) => (
              <tr key={p.id}>
                <td>{p.sku}</td>
                <td>{p.name}</td>
                <td>{p.category}</td>
                <td>&yen;{centsToYuan(p.price_cents)}</td>
                <td className={
                  p.stock === 0 ? 'stock-out' : p.stock <= 5 ? 'stock-low' : 'stock-normal'
                }>
                  {p.stock}
                </td>
                <td>
                  <span className={`badge badge-${p.stock_status === 'low_stock' ? 'pending' : p.stock_status === 'out_of_stock' ? 'cancelled' : 'shipped'}`}>
                    {STOCK_LABELS[p.stock_status] || p.stock_status}
                  </span>
                </td>
                <td>
                  <Link to={`/products/${p.id}/edit`} className="btn btn-sm btn-primary">Edit</Link>
                </td>
              </tr>
            ))
          )}
        </tbody>
      </table>

      <div className="pagination">
        <button disabled={page <= 1} onClick={() => setPage(page - 1)}>Prev</button>
        <span className="page-info">
          Page {data.page} of {data.total_pages} ({data.total} items)
        </span>
        <button disabled={page >= data.total_pages} onClick={() => setPage(page + 1)}>Next</button>
      </div>
    </div>
  );
}
