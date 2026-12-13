import { useCallback, useEffect, useState } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { fetchOrder, payOrder, shipOrder, cancelOrder } from '../api';
import type { Order } from '../types';
import { centsToYuan } from '../utils';

export default function OrderDetail() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const [order, setOrder] = useState<Order | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [actionLoading, setActionLoading] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);
  const [confirmAction, setConfirmAction] = useState<string | null>(null);

  const load = useCallback(() => {
    if (!id) return;
    setLoading(true);
    setError(null);
    fetchOrder(Number(id))
      .then(setOrder)
      .catch((e: Error) => setError(e.message))
      .finally(() => setLoading(false));
  }, [id]);

  useEffect(() => { load(); }, [load]);

  function handleAction(action: 'pay' | 'ship' | 'cancel') {
    if (!order) return;
    if (confirmAction !== action) {
      setConfirmAction(action);
      return;
    }

    setActionLoading(true);
    setActionError(null);
    setConfirmAction(null);

    const fn = action === 'pay' ? payOrder : action === 'ship' ? shipOrder : cancelOrder;
    fn(order.id)
      .then(setOrder)
      .catch((e: Error) => setActionError(e.message))
      .finally(() => setActionLoading(false));
  }

  if (loading) return <div className="loading">Loading order...</div>;
  if (error) return (
    <div>
      <div className="alert alert-error">{error}</div>
      <button className="btn btn-primary" onClick={load}>Retry</button>
    </div>
  );
  if (!order) return null;

  const canPay = order.status === 'pending';
  const canShip = order.status === 'paid';
  const canCancel = order.status === 'pending';

  return (
    <div className="card">
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 16 }}>
        <h2>Order #{order.id}</h2>
        <span className={`badge badge-${order.status}`}>{order.status}</span>
      </div>

      {actionError && <div className="alert alert-error">{actionError}</div>}

      <table style={{ marginBottom: 16 }}>
        <tbody>
          <tr><td><strong>Customer</strong></td><td>{order.customer_name}</td></tr>
          <tr><td><strong>Type</strong></td><td><span className={`badge badge-${order.customer_type}`}>{order.customer_type.toUpperCase()}</span></td></tr>
          <tr><td><strong>Created</strong></td><td>{new Date(order.created_at).toLocaleString()}</td></tr>
          <tr><td><strong>Updated</strong></td><td>{new Date(order.updated_at).toLocaleString()}</td></tr>
        </tbody>
      </table>

      <h3 style={{ marginBottom: 8 }}>Items</h3>
      <table>
        <thead>
          <tr>
            <th>Product</th>
            <th>Unit Price</th>
            <th>Qty</th>
            <th>Subtotal</th>
          </tr>
        </thead>
        <tbody>
          {order.items.map((item, i) => (
            <tr key={i}>
              <td>{item.product_name_snapshot}</td>
              <td>&yen;{centsToYuan(item.unit_price_cents_snapshot)}</td>
              <td>{item.quantity}</td>
              <td>&yen;{centsToYuan(item.subtotal_cents)}</td>
            </tr>
          ))}
        </tbody>
      </table>

      <div style={{ marginTop: 16, textAlign: 'right' }}>
        <p>Subtotal: &yen;{centsToYuan(order.subtotal_cents)}</p>
        <p>Discount: &yen;{centsToYuan(order.discount_cents)}</p>
        <p style={{ fontSize: '1.2rem', fontWeight: 700 }}>Total: &yen;{centsToYuan(order.total_cents)}</p>
      </div>

      <div className="actions" style={{ marginTop: 16 }}>
        {canPay && (
          <button
            className="btn btn-success"
            disabled={actionLoading}
            onClick={() => handleAction('pay')}
          >
            {confirmAction === 'pay' ? 'Confirm Pay?' : 'Pay'}
          </button>
        )}
        {canShip && (
          <button
            className="btn btn-primary"
            disabled={actionLoading}
            onClick={() => handleAction('ship')}
          >
            {confirmAction === 'ship' ? 'Confirm Ship?' : 'Ship'}
          </button>
        )}
        {canCancel && (
          <button
            className="btn btn-danger"
            disabled={actionLoading}
            onClick={() => handleAction('cancel')}
          >
            {confirmAction === 'cancel' ? 'Confirm Cancel?' : 'Cancel'}
          </button>
        )}
        <button className="btn" onClick={() => navigate('/orders')} disabled={actionLoading}>
          Back to Orders
        </button>
      </div>
    </div>
  );
}
