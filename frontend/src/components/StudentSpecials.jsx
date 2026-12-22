import { useState } from 'react';
import { Calculator, Copy, Flame, Gift, Leaf, Sparkles } from 'lucide-react';
import Badge from './Badge';
import Button from './Button';
import Card from './Card';
import { formatPaise } from '../lib/format';

export default function StudentSpecials({ user, onQuickFilter }) {
  const [mealsPerWeek, setMealsPerWeek] = useState(12);
  const [copied, setCopied] = useState(false);

  // Illustrative monthly comparison (4 weeks) — clearly labelled as estimate
  const dailyOrderPaise = mealsPerWeek * 4 * 16500; // ~₹165 avg app order w/ delivery
  const passUnitPaise = user.is_student_verified ? 6480 : 7200; // 30d lunch/dinner avg
  const passMonthlyPaise = mealsPerWeek * 4 * passUnitPaise;
  const savedPaise = Math.max(0, dailyOrderPaise - passMonthlyPaise);

  const referralCode = `CAMPUS-${(user.full_name || 'STUDENT').split(' ')[0].toUpperCase()}10`;

  const copyRef = async () => {
    try {
      await navigator.clipboard.writeText(referralCode);
    } catch {
      // ignore clipboard errors
    }
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <div className="grid gap-3 md:grid-cols-3">
      {/* Savings Calculator */}
      <Card className="space-y-2.5 border-brand/30 bg-gradient-to-br from-brand-soft/70 to-white">
        <div className="flex items-center justify-between">
          <h3 className="flex items-center gap-1.5 text-sm font-bold text-slate-900">
            <Calculator className="h-4 w-4 text-brand-dark" />
            Student Savings Estimator
          </h3>
          <Badge tone="slate" className="text-[10px]">Estimate</Badge>
        </div>
        <label className="block text-[11px] font-semibold text-slate-600">
          Meals per week: <strong className="text-slate-900">{mealsPerWeek}</strong>
          <input
            type="range"
            min="5"
            max="21"
            value={mealsPerWeek}
            onChange={(e) => setMealsPerWeek(Number(e.target.value))}
            className="mt-1 w-full accent-[#FC8019]"
          />
        </label>
        <div className="space-y-1 text-xs tabular-nums">
          <div className="flex justify-between text-slate-600">
            <span>Daily ordering (~₹165/meal)</span>
            <span className="line-through">{formatPaise(dailyOrderPaise)}/mo</span>
          </div>
          <div className="flex justify-between font-bold text-slate-900">
            <span>Campus Meal Pass</span>
            <span>{formatPaise(passMonthlyPaise)}/mo</span>
          </div>
          <div className="rounded-lg bg-emerald-50 px-2.5 py-1.5 text-center text-xs font-extrabold text-emerald-800">
            Est. savings: {formatPaise(savedPaise)} / month
          </div>
        </div>
      </Card>

      {/* Exam Week & Zero-Waste Streak */}
      <Card className="space-y-2.5">
        <div className="flex items-center justify-between">
          <h3 className="flex items-center gap-1.5 text-sm font-bold text-slate-900">
            <Sparkles className="h-4 w-4 text-brand-dark" />
            Student Specials
          </h3>
          <Badge tone="green">New</Badge>
        </div>
        <div className="flex flex-wrap gap-1.5">
          <button
            type="button"
            onClick={() => onQuickFilter('light')}
            className="inline-flex items-center gap-1 rounded-full border border-emerald-200 bg-emerald-50 px-2.5 py-1 text-[11px] font-semibold text-emerald-800 hover:border-emerald-400"
          >
            <Leaf className="h-3 w-3" /> Exam-Light Meals
          </button>
          <button
            type="button"
            onClick={() => onQuickFilter('millet')}
            className="inline-flex items-center gap-1 rounded-full border border-amber-200 bg-amber-50 px-2.5 py-1 text-[11px] font-semibold text-amber-800 hover:border-amber-400"
          >
            <Flame className="h-3 w-3" /> High-Protein
          </button>
          <button
            type="button"
            onClick={() => onQuickFilter('idli')}
            className="inline-flex items-center gap-1 rounded-full border border-brand/30 bg-brand-soft px-2.5 py-1 text-[11px] font-semibold text-brand-dark hover:border-brand"
          >
            8 AM Lab Breakfast
          </button>
        </div>
        <div className="rounded-xl bg-stone-50 p-2.5 text-[11px] text-slate-600">
          <strong className="text-slate-900">Zero-Waste Streak:</strong> Pre-confirming meals before 9 PM IST helps kitchens cook exact counts — reducing ~70g leftover food per meal!
        </div>
      </Card>

      {/* Hostel Friend Referral */}
      <Card className="flex flex-col justify-between gap-2.5">
        <div>
          <div className="flex items-center justify-between">
            <h3 className="flex items-center gap-1.5 text-sm font-bold text-slate-900">
              <Gift className="h-4 w-4 text-brand-dark" />
              Refer a Wingmate
            </h3>
            <Badge tone="orange">Demo</Badge>
          </div>
          <p className="mt-1 text-xs text-slate-600">
            Share your hostel invite code — both of you unlock <strong>₹100 simulated meal credit</strong> after their first 15-day pass.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <code className="flex-1 rounded-xl border border-dashed border-brand/50 bg-brand-soft/60 px-3 py-2 text-center text-xs font-extrabold tracking-wider text-brand-dark">
            {referralCode}
          </code>
          <Button variant="secondary" onClick={copyRef} className="px-3 py-2 text-xs">
            <Copy className="h-3.5 w-3.5" /> {copied ? 'Copied!' : 'Copy'}
          </Button>
        </div>
      </Card>
    </div>
  );
}
