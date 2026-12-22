import { useEffect, useState } from 'react';
import { ArrowLeft, ShieldCheck, Star } from 'lucide-react';
import Badge from '../components/Badge';
import Button from '../components/Button';
import Card from '../components/Card';
import { apiRequest } from '../lib/api';
import { formatPaise } from '../lib/format';
import { getKitchenPhoto } from '../lib/media';

const DROP_POINTS = ['Hostel Block A', 'Hostel Block B', 'Main Gate', 'Off-campus PG (Kollam Road)'];

export default function KitchenDetail({ kitchenId, user, onBack, onSubscribed }) {
  const [detail, setDetail] = useState(null);
  const [durationKey, setDurationKey] = useState('15d');
  const [mealTypes, setMealTypes] = useState(['lunch', 'dinner']);
  const [isNonveg, setIsNonveg] = useState(false);
  const [dropPoint, setDropPoint] = useState(user.drop_point || 'Hostel Block A');
  const [timeSlot, setTimeSlot] = useState('12:30 - 01:30 PM');
  const [payMethod, setPayMethod] = useState('UPI_MOCK');
  const [quote, setQuote] = useState(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState('');

  useEffect(() => {
    apiRequest(`/student/kitchens/${kitchenId}`)
      .then((res) => {
        setDetail(res);
        if (res.kitchen.is_pure_veg) setIsNonveg(false);
      })
      .catch((e) => setErr(e.message));
  }, [kitchenId]);

  useEffect(() => {
    if (!detail || mealTypes.length === 0) return;
    apiRequest('/student/plan/quote', {
      method: 'POST',
      body: JSON.stringify({
        kitchen_id: kitchenId,
        duration_key: durationKey,
        meal_types: mealTypes,
        is_nonveg: isNonveg
      })
    })
      .then(setQuote)
      .catch((e) => setErr(e.message));
  }, [detail, kitchenId, durationKey, mealTypes, isNonveg]);

  const toggleMeal = (mt) => {
    setMealTypes((prev) => {
      if (prev.includes(mt)) {
        return prev.length > 1 ? prev.filter((x) => x !== mt) : prev;
      }
      return [...prev, mt];
    });
  };

  const checkout = async () => {
    setBusy(true);
    setErr('');
    try {
      const res = await apiRequest('/student/checkout', {
        method: 'POST',
        body: JSON.stringify({
          kitchen_id: kitchenId,
          duration_key: durationKey,
          meal_types: mealTypes,
          is_nonveg: isNonveg,
          drop_point: dropPoint,
          time_slot: timeSlot,
          payment_method: payMethod,
          use_credits: true
        })
      });
      onSubscribed(res);
    } catch (e) {
      setErr(e.message);
    } finally {
      setBusy(false);
    }
  };

  if (!detail) {
    return <p className="py-6 text-center text-sm text-slate-500">{err || 'Loading kitchen...'}</p>;
  }

  const { kitchen, profile, weekly_menu, reviews, available_durations } = detail;

  return (
    <div className="space-y-4">
      <button type="button" onClick={onBack} className="inline-flex items-center gap-1 text-xs font-semibold text-slate-600 hover:text-slate-900">
        <ArrowLeft className="h-3.5 w-3.5" /> Back to verified kitchens
      </button>

      {/* Kitchen Header */}
      <Card className="overflow-hidden p-0">
        <div className="relative h-48 w-full bg-stone-100">
          <img src={getKitchenPhoto(kitchen.id)} alt={kitchen.name} className="h-full w-full object-cover" />
          <div className="absolute inset-0 bg-gradient-to-t from-black/75 via-black/20 to-transparent" />
          <div className="absolute bottom-3 left-4 right-4 flex flex-wrap items-end justify-between gap-2 text-white">
            <div>
              <h1 className="text-xl font-extrabold">{kitchen.name}</h1>
              <p className="text-xs text-stone-200">{kitchen.tagline} · {kitchen.area}</p>
            </div>
            <Badge tone={kitchen.is_pure_veg ? 'green' : 'amber'}>
              {kitchen.is_pure_veg ? 'Pure Veg' : 'Veg + Non-veg'}
            </Badge>
          </div>
        </div>
        <div className="space-y-1.5 p-4">
          <div className="flex flex-wrap gap-3 text-xs text-slate-600">
            <span className="inline-flex items-center gap-1 font-semibold text-slate-900">
              <Star className="h-3.5 w-3.5 fill-brand text-brand" /> {kitchen.avg_rating} ({kitchen.total_ratings})
            </span>
            <span className="inline-flex items-center gap-1 text-emerald-700">
              <ShieldCheck className="h-3.5 w-3.5" /> {kitchen.hygiene_rating}
            </span>
            <span>FSSAI: {kitchen.fssai_number}</span>
          </div>
          <p className="text-xs text-slate-500">{profile.hygiene_notes}</p>
        </div>
      </Card>

      {/* Plan Builder & Checkout */}
      <div className="grid gap-4 lg:grid-cols-2">
        <Card className="space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-bold text-slate-900">Build your meal pass</h2>
            <Badge tone="slate">Sample pricing</Badge>
          </div>

          <div>
            <p className="mb-1.5 text-xs font-semibold text-slate-600">Duration</p>
            <div className="grid grid-cols-3 gap-2">
              {available_durations.map((d) => (
                <button
                  key={d.key}
                  type="button"
                  onClick={() => setDurationKey(d.key)}
                  className={`rounded-xl border p-2 text-center text-xs transition ${
                    durationKey === d.key
                      ? 'border-brand bg-brand-soft font-bold text-brand-dark'
                      : 'border-stone-200 bg-stone-50 text-slate-700'
                  }`}
                >
                  <div>{d.label}</div>
                  <div className="text-[11px] opacity-80">{d.discount_pct}% off</div>
                </button>
              ))}
            </div>
          </div>

          <div>
            <p className="mb-1.5 text-xs font-semibold text-slate-600">Daily meals (multi-select)</p>
            <div className="grid grid-cols-3 gap-2">
              {[
                { key: 'breakfast', label: 'Breakfast', price: '₹50' },
                { key: 'lunch', label: 'Lunch', price: '₹80' },
                { key: 'dinner', label: 'Dinner', price: '₹80' }
              ].map((m) => (
                <button
                  key={m.key}
                  type="button"
                  onClick={() => toggleMeal(m.key)}
                  className={`rounded-xl border p-2 text-center text-xs ${
                    mealTypes.includes(m.key)
                      ? 'border-brand bg-brand-soft font-bold text-brand-dark'
                      : 'border-stone-200 bg-stone-50 text-slate-600'
                  }`}
                >
                  <div>{m.label}</div>
                  <div className="text-[11px]">{m.price}</div>
                </button>
              ))}
            </div>
          </div>

          {!kitchen.is_pure_veg && (
            <div>
              <p className="mb-1.5 text-xs font-semibold text-slate-600">Diet (+₹20/meal for non-veg)</p>
              <div className="grid grid-cols-2 gap-2">
                <button
                  type="button"
                  onClick={() => setIsNonveg(false)}
                  className={`rounded-xl border p-2 text-xs font-semibold ${!isNonveg ? 'border-veg bg-emerald-50 text-emerald-800' : 'border-stone-200'}`}
                >
                  Veg
                </button>
                <button
                  type="button"
                  onClick={() => setIsNonveg(true)}
                  className={`rounded-xl border p-2 text-xs font-semibold ${isNonveg ? 'border-nonveg bg-red-50 text-red-800' : 'border-stone-200'}`}
                >
                  Non-veg (+₹20/meal)
                </button>
              </div>
            </div>
          )}

          <div className="grid grid-cols-2 gap-2">
            <label className="text-xs font-semibold text-slate-600">
              Drop point
              <select
                value={dropPoint}
                onChange={(e) => setDropPoint(e.target.value)}
                className="mt-1 w-full rounded-xl border border-stone-300 bg-stone-50 px-2.5 py-2 text-xs"
              >
                {DROP_POINTS.map((dp) => <option key={dp}>{dp}</option>)}
              </select>
            </label>
            <label className="text-xs font-semibold text-slate-600">
              Preferred slot
              <select
                value={timeSlot}
                onChange={(e) => setTimeSlot(e.target.value)}
                className="mt-1 w-full rounded-xl border border-stone-300 bg-stone-50 px-2.5 py-2 text-xs"
              >
                <option>12:30 - 01:30 PM</option>
                <option>01:00 - 02:00 PM</option>
              </select>
            </label>
          </div>
        </Card>

        <Card className="flex flex-col justify-between gap-4 border-brand/40 bg-brand-soft/30">
          <div className="space-y-2">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-bold text-slate-900">Checkout summary (Mock)</h3>
              {user.is_student_verified ? <Badge tone="green">Student -10%</Badge> : <Badge tone="slate">Regular price</Badge>}
            </div>
            {quote && (
              <div className="space-y-1.5 text-xs text-slate-700 tabular-nums">
                <div className="flex justify-between"><span>List total ({quote.days} days)</span><span>{formatPaise(quote.gross_total_paise)}</span></div>
                {quote.duration_discount_paise > 0 && (
                  <div className="flex justify-between text-emerald-700"><span>Duration discount ({quote.discount_pct}%)</span><span>-{formatPaise(quote.duration_discount_paise)}</span></div>
                )}
                {quote.student_discount_paise > 0 && (
                  <div className="flex justify-between text-emerald-700"><span>Student verification (10%)</span><span>-{formatPaise(quote.student_discount_paise)}</span></div>
                )}
                <div className="flex justify-between border-t border-dashed border-stone-300 pt-2 text-base font-extrabold text-slate-900">
                  <span>Total paid (integer paise)</span>
                  <span>{formatPaise(quote.total_paid_paise)}</span>
                </div>
                <p className="text-[11px] text-slate-500">
                  Skip credit equals exact paid price per meal (e.g. lunch = {formatPaise(quote.per_meal_paid_paise?.lunch || quote.per_meal_paid_paise?.[mealTypes[0]])}).
                </p>
              </div>
            )}
            <div className="flex gap-2 pt-1">
              {['UPI_MOCK', 'WALLET_MOCK'].map((m) => (
                <button
                  key={m}
                  type="button"
                  onClick={() => setPayMethod(m)}
                  className={`flex-1 rounded-xl border py-2 text-xs font-semibold ${payMethod === m ? 'border-brand bg-white text-brand-dark' : 'border-stone-200 bg-stone-50 text-slate-600'}`}
                >
                  {m === 'UPI_MOCK' ? 'Mock UPI' : 'Mock Wallet'}
                </button>
              ))}
            </div>
          </div>
          {err && <p className="text-xs font-semibold text-red-600">{err}</p>}
          <Button disabled={busy || !quote} onClick={checkout} className="w-full">
            {busy ? 'Processing...' : `Pay (Simulated) · ${quote ? formatPaise(quote.total_paid_paise) : ''}`}
          </Button>
        </Card>
      </div>

      {/* Weekly Menu (7 days x 3 meals) */}
      <Card className="space-y-2 overflow-x-auto">
        <h2 className="text-sm font-bold text-slate-900">Weekly Menu (MongoDB · 7 days × 3 meals)</h2>
        <table className="w-full min-w-[520px] text-left text-xs">
          <thead>
            <tr className="border-b border-stone-200 text-slate-500">
              <th className="py-1.5 pr-2">Day</th>
              <th className="py-1.5 pr-2">Breakfast</th>
              <th className="py-1.5 pr-2">Lunch</th>
              <th className="py-1.5">Dinner</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-stone-100">
            {(weekly_menu.days || []).map((d) => (
              <tr key={d.day}>
                <td className="py-2 pr-2 font-bold text-slate-900">{d.day}</td>
                <td className="py-2 pr-2 text-slate-700">{isNonveg && d.breakfast?.nonveg ? d.breakfast.nonveg : d.breakfast?.veg}</td>
                <td className="py-2 pr-2 text-slate-700">{isNonveg && d.lunch?.nonveg ? d.lunch.nonveg : d.lunch?.veg}</td>
                <td className="py-2 text-slate-700">{isNonveg && d.dinner?.nonveg ? d.dinner.nonveg : d.dinner?.veg}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </Card>

      {/* Reviews */}
      <Card className="space-y-2">
        <h2 className="text-sm font-bold text-slate-900">Recent Student Reviews</h2>
        <div className="space-y-2">
          {(reviews || []).map((r, idx) => (
            <div key={idx} className="rounded-xl bg-stone-50 p-2.5 text-xs">
              <div className="flex items-center justify-between">
                <span className="font-bold text-slate-900">{r.user_name}</span>
                <Badge tone="orange">{r.rating}/5 ★</Badge>
              </div>
              <p className="mt-0.5 text-slate-600">{r.comment}</p>
            </div>
          ))}
        </div>
      </Card>
    </div>
  );
}
