import { useCallback, useEffect, useState } from 'react';
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { RefreshCw, Wifi, WifiOff } from 'lucide-react';
import Badge from '../components/Badge';
import Button from '../components/Button';
import Card from '../components/Card';
import { apiRequest } from '../lib/api';
import { formatPaise } from '../lib/format';
import { useForecastSocket } from '../lib/ws';

export default function KitchenDashboard() {
  const [kitchens, setKitchens] = useState([]);
  const [selectedId, setSelectedId] = useState('kit_annapurna');
  const [forecast, setForecast] = useState(null);
  const [summary, setSummary] = useState(null);
  const [menuDays, setMenuDays] = useState([]);
  const [prepared, setPrepared] = useState('64');
  const [leftover, setLeftover] = useState('1');
  const [msg, setMsg] = useState('');

  // Onboarding form
  const [newName, setNewName] = useState('');
  const [newArea, setNewArea] = useState('');
  const [newFssai, setNewFssai] = useState('');
  const [newLast4, setNewLast4] = useState('4321');

  const onWsUpdate = useCallback((payload) => {
    setForecast((prev) => ({ ...prev, ...payload }));
  }, []);
  const wsConnected = useForecastSocket(selectedId, onWsUpdate);

  const loadData = async (kid = selectedId) => {
    const [kRes, fRes, sRes, mRes] = await Promise.all([
      apiRequest('/kitchen/mine'),
      apiRequest(`/kitchen/${kid}/forecast`),
      apiRequest(`/kitchen/${kid}/summary`),
      apiRequest(`/kitchen/${kid}/menu`)
    ]);
    setKitchens(kRes.kitchens || []);
    setForecast(fRes);
    setSummary(sRes);
    setMenuDays(mRes.days || []);
  };

  const updateMenuDish = (dayIdx, mealType, val) => {
    setMenuDays((prev) =>
      prev.map((d, i) =>
        i === dayIdx ? { ...d, [mealType]: { ...(d[mealType] || {}), veg: val } } : d
      )
    );
  };

  const saveMenu = async () => {
    try {
      await apiRequest(`/kitchen/${selectedId}/menu`, {
        method: 'PUT',
        body: JSON.stringify({ days: menuDays })
      });
      setMsg('Weekly menu saved to MongoDB & re-indexed via outbox (ES + Qdrant).');
    } catch (err) {
      setMsg(err.message);
    }
  };

  useEffect(() => {
    loadData(selectedId).catch(() => {});
  }, [selectedId]);

  const rebuild = async () => {
    const res = await apiRequest(`/kitchen/${selectedId}/forecast/rebuild`, { method: 'POST' });
    setForecast(res.forecast);
    setMsg('Forecast rebuilt cleanly from PostgreSQL ground truth.');
  };

  const submitService = async (e) => {
    e.preventDefault();
    try {
      const res = await apiRequest(`/kitchen/${selectedId}/service-report`, {
        method: 'POST',
        body: JSON.stringify({
          meal_type: 'lunch',
          prepared_count: Number(prepared),
          leftover_count: Number(leftover)
        })
      });
      setMsg(`Saved post-service report — waste: ${res.waste_per_100} per 100 meals.`);
      await loadData(selectedId);
    } catch (err) {
      setMsg(err.message);
    }
  };

  const submitOnboard = async (e) => {
    e.preventDefault();
    try {
      const res = await apiRequest('/kitchen/onboard', {
        method: 'POST',
        body: JSON.stringify({
          name: newName,
          area: newArea,
          fssai_number: newFssai,
          bank_account_last4: newLast4
        })
      });
      setMsg(`Kitchen submitted (${res.onboarding_status}). Hidden from students until Admin verifies.`);
      setNewName('');
      setNewArea('');
      setNewFssai('');
      await loadData(selectedId);
    } catch (err) {
      setMsg(err.message);
    }
  };

  const chartData = forecast
    ? ['breakfast', 'lunch', 'dinner'].map((mt) => ({
        meal: mt[0].toUpperCase() + mt.slice(1),
        veg: forecast.by_meal[mt].veg,
        nonveg: forecast.by_meal[mt].nonveg,
        skipped: forecast.by_meal[mt].skipped
      }))
    : [];

  return (
    <div className="space-y-4">
      <Card className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <h1 className="text-lg font-extrabold text-slate-900">Cloud Kitchen Console</h1>
            <Badge tone={wsConnected ? 'green' : 'amber'}>
              {wsConnected ? <Wifi className="h-3 w-3" /> : <WifiOff className="h-3 w-3" />}
              {wsConnected ? 'Live WebSocket' : 'Reconnecting'}
            </Badge>
            <Badge tone="slate">Sample data</Badge>
          </div>
          <p className="text-xs text-slate-600">Updates automatically without refresh when any student skips or confirms tomorrow’s meal.</p>
        </div>
        <div className="flex items-center gap-2">
          <select
            value={selectedId}
            onChange={(e) => setSelectedId(e.target.value)}
            className="rounded-xl border border-stone-300 bg-stone-50 px-3 py-2 text-xs font-semibold"
          >
            {kitchens.map((k) => (
              <option key={k.id} value={k.id}>{k.name} ({k.onboarding_status})</option>
            ))}
          </select>
          <Button variant="secondary" onClick={rebuild} className="text-xs">
            <RefreshCw className="h-3.5 w-3.5" /> Rebuild
          </Button>
        </div>
      </Card>

      {msg && <p className="rounded-xl bg-brand-soft px-3 py-2 text-xs font-semibold text-brand-dark">{msg}</p>}

      {forecast && (
        <>
          <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
            <Card>
              <div className="text-xs font-semibold text-slate-500">To cook tomorrow</div>
              <div className="mt-1 text-3xl font-extrabold tabular-nums text-slate-900">{forecast.totals.to_cook}</div>
              <div className="text-[11px] text-slate-600">{forecast.totals.veg} Veg · {forecast.totals.nonveg} Non-veg</div>
            </Card>
            <Card>
              <div className="text-xs font-semibold text-slate-500">Skipped</div>
              <div className="mt-1 text-3xl font-extrabold tabular-nums text-amber-700">{forecast.totals.skipped}</div>
              <div className="text-[11px] text-slate-600">Before 9 PM IST</div>
            </Card>
            <Card className="border-brand/40 bg-brand-soft/60">
              <div className="text-xs font-semibold text-brand-dark">Suggested prep (×1.05)</div>
              <div className="mt-1 text-3xl font-extrabold tabular-nums text-slate-900">{forecast.totals.suggested_prep}</div>
              <div className="text-[11px] text-slate-600">ceil(count × 1.05)</div>
            </Card>
            <Card>
              <div className="text-xs font-semibold text-slate-500">Partner payout (est.)</div>
              <div className="mt-1 text-2xl font-extrabold tabular-nums text-emerald-700">
                {summary ? formatPaise(summary.estimated_partner_payout_paise) : '—'}
              </div>
              <div className="text-[11px] text-slate-600">Rating {summary?.avg_rating ?? 4.5}★</div>
            </Card>
          </div>

          <div className="grid gap-4 lg:grid-cols-2">
            <Card className="space-y-2">
              <h2 className="text-sm font-bold text-slate-900">Tomorrow’s forecast by meal type</h2>
              <div className="h-56 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={chartData}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E7E5E4" />
                    <XAxis dataKey="meal" tick={{ fontSize: 12 }} />
                    <YAxis tick={{ fontSize: 12 }} />
                    <Tooltip />
                    <Bar dataKey="veg" stackId="a" fill="#16803C" name="Veg" />
                    <Bar dataKey="nonveg" stackId="a" fill="#C43B2B" name="Non-veg" />
                    <Bar dataKey="skipped" fill="#FC8019" name="Skipped" />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </Card>

            <Card className="space-y-2">
              <h2 className="text-sm font-bold text-slate-900">Delivery batches by drop point</h2>
              <div className="grid gap-2 sm:grid-cols-2">
                {forecast.batches.map((b) => (
                  <div key={b.drop_point} className="rounded-xl border border-stone-200 bg-stone-50 p-3 text-xs">
                    <div className="font-bold text-slate-900">{b.drop_point}</div>
                    <div className="mt-1 text-2xl font-extrabold tabular-nums text-slate-900">{b.total}</div>
                    <div className="text-[11px] text-slate-600">{b.veg} Veg · {b.nonveg} Non-veg</div>
                    <div className="mt-1 text-[10px] text-slate-500">B:{b.breakfast} · L:{b.lunch} · D:{b.dinner}</div>
                  </div>
                ))}
              </div>
            </Card>
          </div>
        </>
      )}

      {/* Weekly Menu Editor (MongoDB) */}
      {menuDays.length > 0 && (
        <Card className="space-y-3 overflow-x-auto">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-sm font-bold text-slate-900">Weekly Menu Editor (MongoDB → Outbox → ES &amp; Qdrant)</h2>
            <Button onClick={saveMenu} className="px-3 py-1.5 text-xs">Save Menu</Button>
          </div>
          <table className="w-full min-w-[540px] text-left text-xs">
            <thead>
              <tr className="border-b border-stone-200 text-slate-500">
                <th className="py-1.5 pr-2">Day</th>
                <th className="py-1.5 pr-2">Breakfast (Veg)</th>
                <th className="py-1.5 pr-2">Lunch (Veg)</th>
                <th className="py-1.5">Dinner (Veg)</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-stone-100">
              {menuDays.map((d, idx) => (
                <tr key={d.day}>
                  <td className="py-1.5 pr-2 font-bold text-slate-900">{d.day}</td>
                  {['breakfast', 'lunch', 'dinner'].map((mt) => (
                    <td key={mt} className="py-1.5 pr-2">
                      <input
                        value={d[mt]?.veg || ''}
                        onChange={(e) => updateMenuDish(idx, mt, e.target.value)}
                        className="w-full rounded-lg border border-stone-200 bg-stone-50 px-2 py-1 text-xs focus:border-brand focus:outline-none"
                      />
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}

      {/* After-Service Waste Report + Kitchen Onboarding */}
      <div className="grid gap-4 lg:grid-cols-2">
        <Card className="space-y-3">
          <h2 className="text-sm font-bold text-slate-900">After-service waste log</h2>
          <form onSubmit={submitService} className="grid grid-cols-2 gap-2 text-xs">
            <label className="font-semibold text-slate-600">
              Prepared count
              <input value={prepared} onChange={(e) => setPrepared(e.target.value)} type="number" min="0" className="mt-1 w-full rounded-xl border border-stone-300 bg-stone-50 px-3 py-2" />
            </label>
            <label className="font-semibold text-slate-600">
              Leftover count
              <input value={leftover} onChange={(e) => setLeftover(e.target.value)} type="number" min="0" className="mt-1 w-full rounded-xl border border-stone-300 bg-stone-50 px-3 py-2" />
            </label>
            <Button type="submit" className="col-span-2 text-xs">Save Prepared &amp; Leftover Counts</Button>
          </form>
        </Card>

        <Card className="space-y-3">
          <h2 className="text-sm font-bold text-slate-900">Onboard a new cloud kitchen (masked bank)</h2>
          <form onSubmit={submitOnboard} className="grid grid-cols-2 gap-2 text-xs">
            <input required value={newName} onChange={(e) => setNewName(e.target.value)} placeholder="Kitchen name" className="rounded-xl border border-stone-300 bg-stone-50 px-3 py-2" />
            <input required value={newArea} onChange={(e) => setNewArea(e.target.value)} placeholder="Campus area" className="rounded-xl border border-stone-300 bg-stone-50 px-3 py-2" />
            <input required value={newFssai} onChange={(e) => setNewFssai(e.target.value)} placeholder="FSSAI (14 digits)" className="rounded-xl border border-stone-300 bg-stone-50 px-3 py-2" />
            <input value={newLast4} onChange={(e) => setNewLast4(e.target.value.slice(0, 4))} placeholder="Bank last 4 (mock)" className="rounded-xl border border-stone-300 bg-stone-50 px-3 py-2" />
            <Button type="submit" variant="secondary" className="col-span-2 text-xs">Submit for Admin Review</Button>
          </form>
        </Card>
      </div>
    </div>
  );
}
