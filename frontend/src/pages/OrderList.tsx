import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { fetchOrders } from '../api';
import type { Order, Paginated } from '../types';
import { centsToYuan } from '../utils';

const STATUS_OPTIONS = [
  { value: '', label: 'All' },
  { value: 'pending', label: 'Pending' },
  { value: 'paid', label: 'Paid' },
  { value: 'shipped', label: 'Shipped' },
  { value: 'cancelled', label: 'Cancelled' },
];

export default function OrderList() {
  const [data, setData] = useState<Paginated<Order> | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [page, setPage] = useState(1);
  const [status, setStatus] = useState('');
  const pageSize = 20;

  const load = useCallback(() => {
    setLoading(true);
    setError(null);
    fetchOrders({ page, page_size: pageSize, status: status || undefined })
      .then(setData)
      .catch((e: Error) => setError(e.message))
      .finally(() => setLoading(false));
  }, [page, status]);

  useEffect(() => { load(); }, [load]);
  useEffect(() => { setPage(1); }, [status]);

  if (loading) return <div className="loading">Loading orders...</div>;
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
          <label>Status</label>
          <select value={status} onChange={(e) => setStatus(e.target.value)}>
            {STATUS_OPTIONS.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
          </select>
        </div>
      </div>

      <table>
        <thead>
          <tr>
            <th>ID</th>
            <th>Customer</th>
            <th>Type</th>
            <th>Total</th>
            <th>Status</th>
            <th>Created</th>
            <th>Actions</th>
          </tr>
        </thead>
        <tbody>
          {data.items.length === 0 ? (
            <tr><td colSpan={7} className="empty">No orders found</td></tr>
          ) : (
            data.items.map((o) => (
              <tr key={o.id}>
                <td>#{o.id}</td>
                <td>{o.customer_name}</td>
                <td>
                  <span className={`badge badge-${o.customer_type}`}>{o.customer_type.toUpperCase()}</span>
                </td>
                <td>&yen;{centsToYuan(o.total_cents)}</td>
                <td><span className={`badge badge-${o.status}`}>{o.status}</span></td>
                <td>{new Date(o.created_at).toLocaleString()}</td>
                <td>
                  <Link to={`/orders/${o.id}`} className="btn btn-sm btn-primary">View</Link>
                </td>
              </tr>
            ))
          )}
        </tbody>
      </table>

      <div className="pagination">
        <button disabled={page <= 1} onClick={() => setPage(page - 1)}>Prev</button>
        <span className="page-info">Page {data.page} of {data.total_pages} ({data.total} orders)</span>
        <button disabled={page >= data.total_pages} onClick={() => setPage(page + 1)}>Next</button>
      </div>
    </div>
  );
}
