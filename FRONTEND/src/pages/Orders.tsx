import React, { useEffect, useMemo, useState } from 'react';
import { pharmacyAPI } from '@/lib/api';
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { useNavigate } from 'react-router-dom';

type Order = {
  id: string;
  date: string;
  total: number;
  status: 'pending' | 'processing' | 'shipped' | 'delivered';
  items: Array<{ productId: string; productName?: string; quantity: number; price: number }>;
  payment?: { method: 'card' | 'upi' | 'cod'; brand?: string; last4?: string; upiId?: string };
};

const statusVariant = (s: Order['status']) => {
  switch (s) {
    case 'pending':
      return 'secondary';
    case 'processing':
      return 'default';
    case 'shipped':
      return 'default';
    case 'delivered':
      return 'default';
    default:
      return 'secondary';
  }
};

const Orders: React.FC = () => {
  const [orders, setOrders] = useState<Order[]>([]);
  const [search, setSearch] = useState('');
  const [loading, setLoading] = useState(false);
  const navigate = useNavigate();

  const load = async () => {
    try {
      setLoading(true);
      const res = await pharmacyAPI.getOrders();
      setOrders(res.data || []);
    } catch (err) {
      console.error('Failed to load orders', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    if (!q) return orders;
    return orders.filter((o) =>
      o.id.toLowerCase().includes(q) ||
      String(o.total).includes(q) ||
      (o.items || []).some((it) => (it.productName || '').toLowerCase().includes(q))
    );
  }, [orders, search]);

  return (
    <div className="p-6 max-w-4xl space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-3xl font-bold">My Orders</h1>
        <Button variant="outline" onClick={load} disabled={loading}>{loading ? 'Refreshing…' : 'Refresh'}</Button>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Order History</CardTitle>
          <CardDescription>Track and manage your medicine orders</CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="flex items-center gap-3">
            <Input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Search by ID, item, or total" />
          </div>

          {filtered.length === 0 ? (
            <div className="text-sm text-muted-foreground">No orders found.</div>
          ) : (
            <div className="space-y-4">
              {filtered.map((o) => (
                <Card key={o.id}>
                  <CardContent className="pt-6">
                    <div className="flex items-center justify-between">
                      <div>
                        <div className="flex items-center gap-2">
                          <span className="font-semibold">Order #{o.id}</span>
                          <Badge variant={statusVariant(o.status)}>{o.status}</Badge>
                        </div>
                        <div className="text-sm text-muted-foreground">{new Date(o.date).toLocaleString()}</div>
                      </div>
                      <div className="text-right">
                        <div className="font-semibold">${o.total?.toFixed?.(2) ?? o.total}</div>
                        <div className="text-sm text-muted-foreground">{o.items?.length || 0} items</div>
                        {o.payment ? (
                          <div className="text-xs text-muted-foreground">
                            Payment: {o.payment.method === 'card' ? `Card •••• ${o.payment.last4 || ''}` : o.payment.method === 'upi' ? `UPI ${o.payment.upiId || ''}` : 'Cash on Delivery'}
                          </div>
                        ) : null}
                      </div>
                    </div>
                    <div className="mt-4 flex items-center justify-end gap-2">
                      <Button variant="ghost" onClick={() => navigate(`/orders/${o.id}`)}>View</Button>
                    </div>
                  </CardContent>
                </Card>
              ))}
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
};

export default Orders;
