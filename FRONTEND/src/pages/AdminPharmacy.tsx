import React, { useEffect, useMemo, useState } from 'react';
import { pharmacyAPI } from '@/lib/api';
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { useToast } from '@/hooks/use-toast';

type Product = { id: string; name: string; description: string; price: number; category: string; inStock: boolean; prescriptionRequired: boolean };

const AdminPharmacy: React.FC = () => {
  const [products, setProducts] = useState<Product[]>([]);
  const [q, setQ] = useState('');
  const [category, setCategory] = useState('all');
  const [loading, setLoading] = useState(false);
  const { toast } = useToast();

  const load = async () => {
    try {
      setLoading(true);
      const res = await pharmacyAPI.getProducts();
      setProducts(res.data || []);
    } catch (err) {
      console.error('Failed to load products', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const categories = useMemo(() => ['all', ...Array.from(new Set(products.map((p) => p.category)))], [products]);

  const filtered = useMemo(() => {
    const s = q.trim().toLowerCase();
    return products.filter((p) => (category === 'all' || p.category === category) && (!s || p.name.toLowerCase().includes(s)));
  }, [products, q, category]);

  const updateProduct = async (id: string, patch: Partial<Product>) => {
    try {
      await pharmacyAPI.updateProduct(id, patch);
      toast({ title: 'Product updated' });
      setProducts((prev) => prev.map((p) => (p.id === id ? { ...p, ...patch } : p)));
    } catch (err) {
      console.error('Failed to update product', err);
      toast({ title: 'Update failed', variant: 'destructive' });
    }
  };

  return (
    <div className="p-6 max-w-5xl space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-3xl font-bold">Admin • Pharmacy</h1>
        <Button variant="outline" onClick={load} disabled={loading}>{loading ? 'Refreshing…' : 'Refresh'}</Button>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Products Control</CardTitle>
          <CardDescription>Manage stock and pricing</CardDescription>
        </CardHeader>
        <CardContent>
          <div className="grid md:grid-cols-3 gap-4 items-end mb-4">
            <div className="md:col-span-2">
              <label className="text-sm">Search</label>
              <Input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search products" />
            </div>
            <div>
              <label className="text-sm">Category</label>
              <Select value={category} onValueChange={setCategory}>
                <SelectTrigger><SelectValue /></SelectTrigger>
                <SelectContent>
                  {categories.map((c) => (
                    <SelectItem key={c} value={c}>{c}</SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
          </div>

          <div className="space-y-3">
            {filtered.length === 0 && <div className="text-sm text-muted-foreground">No products found.</div>}
            {filtered.map((p) => (
              <Card key={p.id}>
                <CardContent className="pt-4">
                  <div className="flex items-start justify-between gap-4">
                    <div>
                      <div className="font-semibold">{p.name}</div>
                      <div className="text-sm text-muted-foreground">{p.category} • {p.prescriptionRequired ? 'RX' : 'OTC'}</div>
                      <div className="text-sm text-muted-foreground">{p.description}</div>
                    </div>
                    <div className="text-right space-y-2">
                      <div className="text-sm">Price</div>
                      <Input type="number" value={p.price} onChange={(e) => updateProduct(p.id, { price: Number(e.currentTarget.value) })} />
                      <div className="text-sm">In Stock</div>
                      <Select value={String(p.inStock)} onValueChange={(v) => updateProduct(p.id, { inStock: v === 'true' })}>
                        <SelectTrigger><SelectValue /></SelectTrigger>
                        <SelectContent>
                          <SelectItem value="true">true</SelectItem>
                          <SelectItem value="false">false</SelectItem>
                        </SelectContent>
                      </Select>
                    </div>
                  </div>
                </CardContent>
              </Card>
            ))}
          </div>
        </CardContent>
      </Card>
    </div>
  );
};

export default AdminPharmacy;