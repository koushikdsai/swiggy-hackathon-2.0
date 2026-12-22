import { useEffect, useState } from 'react';
import { CalendarDays, Pause, Play, Star } from 'lucide-react';
import Badge from '../components/Badge';
import Button from '../components/Button';
import Card from '../components/Card';
import DigitalPassCard from '../components/DigitalPassCard';
import McpActivityPanel from '../components/McpActivityPanel';
import { apiRequest } from '../lib/api';
import { formatPaise, shortDate } from '../lib/format';

export default function MyMealPass({ onBrowseKitchens }) {
  const [data, setData] = useState(null);
  const [busyId, setBusyId] = useState('');
  const [msg, setMsg] = useState('');
  const [comment, setComment] = useState('');
  const [compText, setCompText] = useState('');

  const load = async () => {
    const res = await apiRequest('/student/pass');
    setData(res);
  };

  useEffect(() => {
    load().catch(() => {});
  }, []);

  const act = async (path, label, slotId = '') => {
    setBusyId(slotId || path);
    setMsg('');
    try {
      const res = await apiRequest(path, {
        method: 'POST',
        headers: { 'Idempotency-Key': `${path}-${Date.now()}` }
      });
      setMsg(res.message || `${label} updated.`);
      await load();
    } catch (e) {
      setMsg(e.message);
    } finally {
      setBusyId('');
    }
  };

  const rate = async (slotId, stars) => {
    try {
      await apiRequest(`/student/meals/${slotId}/rate`, {
        method: 'POST',
        body: JSON.stringify({ rating: stars, comment })
      });
      setMsg(`Rated ${stars}/5 stars — thank you!`);
      setComment('');
      await load();
    } catch (e) {
      setMsg(e.message);
    }
  };

  const submitComplaint = async (e) => {
    e.preventDefault();
    if (!compText.trim()) return;
    try {
      await apiRequest('/student/complaints', {
        method: 'POST',
        body: JSON.stringify({
          kitchen_id: data.subscription?.kitchen_id,
          category: 'Quality',
          description: compText
        })
      });
      setCompText('');
      setMsg('Complaint submitted to Swiggy campus team.');
      await load();
    } catch (err) {
      setMsg(err.message);
    }
  };

  const saveNote = async (slotId, noteText) => {
    try {
      await apiRequest(`/student/meals/${slotId}/note`, {
        method: 'POST',
        body: JSON.stringify({ note: noteText })
      });
      setMsg(noteText ? `Saved kitchen note: "${noteText}" (forwarded to MCP flow).` : 'Cleared kitchen note.');
      await load();
    } catch (e) {
      setMsg(e.message);
    }
  };

  if (!data) return <p className="py-6 text-center text-sm text-slate-500">Loading pass...</p>;

  if (!data.subscription) {
    return (
      <Card className="space-y-3 py-8 text-center">
        <CalendarDays className="mx-auto h-8 w-8 text-brand" />
        <h2 className="text-lg font-bold text-slate-900">No active Meal Pass yet</h2>
        <p className="text-xs text-slate-600">Pick a verified campus kitchen, customize your plan, and start skipping or confirming tomorrow’s meals.</p>
        <Button onClick={onBrowseKitchens}>Browse Verified Kitchens</Button>
      </Card>
    );
  }

  const sub = data.subscription;
  const activeMealDate =
    data.meal_slots.some((s) => s.meal_date === data.tomorrow_date)
      ? data.tomorrow_date
      : (data.next_modifiable_date || data.meal_slots[0]?.meal_date);
  const tomorrowSlots = data.meal_slots.filter((s) => s.meal_date === activeMealDate);
  const firstLunch = tomorrowSlots.find((s) => s.meal_type === 'lunch') || tomorrowSlots[0];
  const showingNextDay = activeMealDate && activeMealDate !== data.tomorrow_date;

  return (
    <div className="space-y-4">
      {msg && (
        <div className="rounded-xl border border-brand/30 bg-brand-soft px-3 py-2 text-xs font-semibold text-brand-dark">
          {msg}
        </div>
      )}

      {/* Summary & Pause */}
      <Card className="space-y-3 bg-gradient-to-br from-white to-brand-soft/60">
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div>
            <h1 className="text-lg font-extrabold text-slate-900">{sub.kitchen_name}</h1>
            <p className="text-xs text-slate-600">
              {sub.days_total} days · {sub.meal_types.join(', ')} · {sub.is_nonveg ? 'Non-veg' : 'Veg'} · {sub.drop_point}
            </p>
            <p className="mt-0.5 text-[11px] text-slate-500">
              {shortDate(sub.start_date)} → {shortDate(sub.end_date)} {sub.paused_days > 0 ? `(extended +${sub.paused_days}d)` : ''}
            </p>
          </div>
          <Badge tone={sub.status === 'active' ? 'green' : 'amber'}>{sub.status}</Badge>
        </div>

        <div className="grid grid-cols-2 gap-2">
          <div className="rounded-xl border border-stone-200 bg-white p-3">
            <div className="text-[11px] font-semibold uppercase text-slate-500">Plan Paid</div>
            <div className="text-xl font-extrabold tabular-nums text-slate-900">{formatPaise(sub.total_paid_paise)}</div>
          </div>
          <div className="rounded-xl border border-stone-200 bg-white p-3">
            <div className="text-[11px] font-semibold uppercase text-slate-500">Credit Balance</div>
            <div className={`text-xl font-extrabold tabular-nums ${data.user.credit_balance_paise > 0 ? 'text-emerald-700' : 'text-slate-900'}`}>
              {formatPaise(data.user.credit_balance_paise)}
            </div>
          </div>
        </div>

        <div className="flex flex-wrap gap-2">
          {sub.status === 'active' ? (
            <Button variant="secondary" onClick={() => act(`/student/subscriptions/${sub.id}/pause`, 'Plan paused')} className="text-xs">
              <Pause className="h-3.5 w-3.5" /> Pause Plan (extends end date)
            </Button>
          ) : (
            <Button onClick={() => act(`/student/subscriptions/${sub.id}/resume`, 'Plan resumed')} className="text-xs">
              <Play className="h-3.5 w-3.5" /> Resume Plan
            </Button>
          )}
        </div>
      </Card>

      {firstLunch && <DigitalPassCard user={data.user} sub={sub} handoverCode={firstLunch.handover_code} />}

      {/* Tomorrow's Meals (or next modifiable day after 9 PM IST cut-off) */}
      <div className="space-y-2">
        <div className="flex flex-wrap items-center justify-between gap-1">
          <h2 className="text-sm font-bold text-slate-900">
            {showingNextDay ? `Next upcoming meals (${shortDate(activeMealDate)})` : `Tomorrow’s meals (${shortDate(activeMealDate)})`}
          </h2>
          <Badge tone="amber">{showingNextDay ? 'Past 9 PM IST cut-off for tomorrow' : 'Cut-off: 9:00 PM IST'}</Badge>
        </div>
        {tomorrowSlots.map((slot) => (
          <Card key={slot.id} className="space-y-2.5">
            <div className="flex items-start justify-between gap-2">
              <div>
                <div className="flex items-center gap-1.5">
                  <span className="text-sm font-bold capitalize text-slate-900">{slot.meal_type}</span>
                  <Badge tone={slot.is_nonveg ? 'red' : 'green'} className="px-1.5 py-0 text-[10px]">
                    {slot.is_nonveg ? 'Non-veg' : 'Veg'}
                  </Badge>
                </div>
                <p className="text-xs text-slate-700">{slot.dish_name}</p>
                <p className="text-[11px] text-slate-500">
                  Paid: <strong>{formatPaise(slot.paid_price_paise)}</strong> (list {formatPaise(slot.list_price_paise)}) · {slot.time_slot} · Delivery: {slot.delivery_status}
                </p>
              </div>
              <Badge tone={slot.state === 'confirmed' ? 'green' : slot.state === 'skipped' ? 'orange' : slot.state === 'paused' ? 'amber' : 'slate'}>
                {slot.state}
              </Badge>
            </div>
            <div className="flex flex-wrap gap-1.5">
              {['Less spicy', 'No onions', 'Extra sambar', 'No cutlery'].map((preset) => (
                <button
                  key={preset}
                  type="button"
                  onClick={() => saveNote(slot.id, slot.note_to_kitchen === preset ? '' : preset)}
                  className={`rounded-full border px-2.5 py-0.5 text-[11px] font-semibold ${
                    slot.note_to_kitchen === preset
                      ? 'border-brand bg-brand-soft text-brand-dark'
                      : 'border-stone-200 bg-white text-slate-600 hover:border-brand'
                  }`}
                >
                  {preset}
                </button>
              ))}
            </div>
            <div className="flex gap-2">
              <Button
                variant="confirm"
                disabled={!slot.can_modify || busyId === slot.id || slot.state === 'confirmed'}
                onClick={() => act(`/student/meals/${slot.id}/confirm`, 'Meal confirmed', slot.id)}
                className="flex-1 text-xs"
              >
                {slot.state === 'skipped' ? 'Undo Skip & Confirm' : slot.state === 'confirmed' ? 'Confirmed' : 'Confirm'}
              </Button>
              <Button
                variant="secondary"
                disabled={!slot.can_modify || busyId === slot.id || slot.state === 'skipped'}
                onClick={() => act(`/student/meals/${slot.id}/skip`, 'Meal skipped', slot.id)}
                className="flex-1 text-xs"
              >
                {slot.state === 'skipped' ? 'Skipped' : `Skip (+${formatPaise(slot.paid_price_paise)})`}
              </Button>
            </div>
          </Card>
        ))}
      </div>

      {/* Plan Calendar Grid */}
      <Card className="space-y-2">
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-bold text-slate-900">Meal Pass Calendar</h2>
          <Badge tone="slate">{data.meal_slots.length} scheduled slots</Badge>
        </div>
        <div className="grid grid-cols-3 gap-1.5 sm:grid-cols-5 md:grid-cols-7">
          {data.meal_slots.slice(0, 14).map((slot) => (
            <div
              key={slot.id}
              className={`rounded-lg border p-2 text-[10px] ${
                slot.state === 'skipped'
                  ? 'border-brand/40 bg-brand-soft text-brand-dark'
                  : slot.state === 'confirmed'
                  ? 'border-emerald-200 bg-emerald-50 text-emerald-800'
                  : slot.state === 'paused'
                  ? 'border-amber-200 bg-amber-50 text-amber-800'
                  : 'border-stone-200 bg-stone-50 text-slate-600'
              }`}
            >
              <div className="font-bold">{shortDate(slot.meal_date)}</div>
              <div className="capitalize">{slot.meal_type}</div>
              <div className="font-semibold uppercase">{slot.state}</div>
            </div>
          ))}
        </div>
      </Card>

      {/* Rating & Complaint */}
      {firstLunch && (
        <div className="grid gap-3 md:grid-cols-2">
          <Card className="space-y-2">
            <h3 className="text-sm font-bold text-slate-900">Rate meal</h3>
            <input
              value={comment}
              onChange={(e) => setComment(e.target.value)}
              placeholder="Optional comment for the kitchen..."
              className="w-full rounded-xl border border-stone-300 bg-stone-50 px-3 py-2 text-xs"
            />
            <div className="flex gap-1.5">
              {[1, 2, 3, 4, 5].map((s) => (
                <button
                  key={s}
                  type="button"
                  onClick={() => rate(firstLunch.id, s)}
                  className={`rounded-lg border p-2 ${firstLunch.rating >= s ? 'border-brand bg-brand-soft text-brand' : 'border-stone-200 text-stone-300'}`}
                >
                  <Star className="h-4 w-4 fill-current" />
                </button>
              ))}
            </div>
          </Card>
          <Card className="space-y-2">
            <h3 className="text-sm font-bold text-slate-900">Raise a complaint</h3>
            <form onSubmit={submitComplaint} className="space-y-2">
              <input
                value={compText}
                onChange={(e) => setCompText(e.target.value)}
                placeholder="Missing item, late slot, hygiene issue..."
                className="w-full rounded-xl border border-stone-300 bg-stone-50 px-3 py-2 text-xs"
              />
              <Button variant="secondary" type="submit" className="w-full text-xs">
                Submit to Swiggy Campus Team
              </Button>
            </form>
          </Card>
        </div>
      )}

      {/* Credit Ledger */}
      <Card className="space-y-2">
        <h3 className="text-sm font-bold text-slate-900">Append-only Credit Ledger (PostgreSQL)</h3>
        {data.credit_ledger.length === 0 ? (
          <p className="text-xs text-slate-500">Skip tomorrow’s lunch before 9 PM IST to see your exact paid price credited here.</p>
        ) : (
          <div className="space-y-1.5">
            {data.credit_ledger.map((l) => (
              <div key={l.id} className="flex items-center justify-between rounded-lg bg-stone-50 px-3 py-2 text-xs">
                <span className="text-slate-700">{l.note}</span>
                <span className={`font-bold tabular-nums ${l.amount_paise >= 0 ? 'text-emerald-700' : 'text-red-700'}`}>
                  {l.amount_paise >= 0 ? '+' : ''}{formatPaise(l.amount_paise)}
                </span>
              </div>
            ))}
          </div>
        )}
      </Card>

      {/* Swiggy MCP Panel */}
      <McpActivityPanel mealSlotId={firstLunch?.id || null} />
    </div>
  );
}
