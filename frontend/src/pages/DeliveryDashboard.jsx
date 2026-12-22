import { useEffect, useState } from 'react';
import { Bike, CheckCircle2 } from 'lucide-react';
import Badge from '../components/Badge';
import Button from '../components/Button';
import Card from '../components/Card';
import { apiRequest } from '../lib/api';

const STATUS_FLOW = ['preparing', 'picked_up', 'arrived', 'delivered'];

export default function DeliveryDashboard() {
  const [data, setData] = useState({ meal_date: '', batches: [] });
  const [codes, setCodes] = useState({});
  const [msg, setMsg] = useState('');

  const load = async () => {
    const res = await apiRequest('/delivery/batches');
    setData(res);
  };

  useEffect(() => {
    load().catch(() => {});
  }, []);

  const updateStatus = async (orderId, status) => {
    setMsg('');
    try {
      await apiRequest(`/delivery/orders/${orderId}/status`, {
        method: 'POST',
        body: JSON.stringify({ status })
      });
      setMsg(`Order updated to "${status}".`);
      await load();
    } catch (err) {
      setMsg(err.message);
    }
  };

  const verifyHandover = async (orderId) => {
    setMsg('');
    try {
      await apiRequest(`/delivery/orders/${orderId}/handover`, {
        method: 'POST',
        body: JSON.stringify({ code: codes[orderId] || '' })
      });
      setMsg('4-digit handover code verified — order marked delivered!');
      await load();
    } catch (err) {
      setMsg(err.message);
    }
  };

  return (
    <div className="space-y-4">
      <Card className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="flex items-center gap-2 text-lg font-extrabold text-slate-900">
            <Bike className="h-5 w-5 text-brand-dark" />
            Delivery Partner Batch List
          </h1>
          <p className="text-xs text-slate-600">Batched drops for {data.meal_date} — verify student’s 4-digit handover code on delivery.</p>
        </div>
        <Badge tone="slate">{data.batches.length} batches</Badge>
      </Card>

      {msg && <p className="rounded-xl bg-brand-soft px-3 py-2 text-xs font-semibold text-brand-dark">{msg}</p>}

      <div className="space-y-4">
        {data.batches.map((b) => (
          <Card key={`${b.drop_point}-${b.time_slot}`} className="space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-stone-100 pb-2">
              <div>
                <h2 className="text-sm font-bold text-slate-900">{b.drop_point}</h2>
                <p className="text-xs text-slate-500">{b.time_slot} · {b.total_orders} orders (showing first {b.orders.length})</p>
              </div>
              <Badge tone="orange">{b.total_orders} drops</Badge>
            </div>
            <div className="space-y-2">
              {b.orders.map((ord) => (
                <div key={ord.id} className="flex flex-col gap-2 rounded-xl border border-stone-200 bg-stone-50 p-3 text-xs sm:flex-row sm:items-center sm:justify-between">
                  <div>
                    <div className="flex items-center gap-1.5 font-bold text-slate-900">
                      {ord.student_name}
                      <Badge tone={ord.is_nonveg ? 'red' : 'green'} className="px-1.5 py-0 text-[10px]">
                        {ord.is_nonveg ? 'NV' : 'V'}
                      </Badge>
                    </div>
                    <p className="text-slate-600">{ord.kitchen_name} · {ord.dish_name} ({ord.meal_type})</p>
                    <p className="text-[11px] text-slate-500">Status: <strong>{ord.delivery_status}</strong> · Code hint: {ord.handover_hint}</p>
                  </div>
                  <div className="flex flex-wrap items-center gap-1.5">
                    {ord.delivery_status === 'delivered' ? (
                      <Badge tone="green"><CheckCircle2 className="h-3.5 w-3.5" /> Delivered</Badge>
                    ) : (
                      <>
                        <select
                          value={ord.delivery_status}
                          onChange={(e) => updateStatus(ord.id, e.target.value)}
                          className="rounded-lg border border-stone-300 bg-white px-2 py-1 text-xs"
                        >
                          {STATUS_FLOW.map((s) => <option key={s} value={s}>{s}</option>)}
                        </select>
                        <input
                          maxLength={4}
                          value={codes[ord.id] || ''}
                          onChange={(e) => setCodes((prev) => ({ ...prev, [ord.id]: e.target.value.replace(/\D/g, '') }))}
                          placeholder="4-digit code"
                          className="w-24 rounded-lg border border-stone-300 bg-white px-2 py-1 text-center font-mono text-xs"
                        />
                        <Button variant="confirm" onClick={() => verifyHandover(ord.id)} className="px-3 py-1 text-xs">
                          Verify
                        </Button>
                      </>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </Card>
        ))}
      </div>
    </div>
  );
}
