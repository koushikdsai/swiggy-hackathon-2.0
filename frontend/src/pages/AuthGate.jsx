import { useState } from 'react';
import { Bike, ChefHat, GraduationCap, Shield } from 'lucide-react';
import Badge from '../components/Badge';
import Button from '../components/Button';
import Card from '../components/Card';
import { apiRequest, setStoredToken } from '../lib/api';
import { HERO_BANNER_URL } from '../lib/media';

const DEMO_ROLES = [
  { role: 'student', label: 'Student', sub: 'Aarav Sharma', icon: GraduationCap },
  { role: 'kitchen', label: 'Kitchen Partner', sub: 'Annapurna Kitchen', icon: ChefHat },
  { role: 'delivery', label: 'Delivery Partner', sub: 'Ravi Kumar', icon: Bike },
  { role: 'admin', label: 'Swiggy Admin', sub: 'Campus Ops', icon: Shield }
];

export default function AuthGate({ onAuthenticated }) {
  const [phone, setPhone] = useState('9876543210');
  const [otp, setOtp] = useState('');
  const [devOtp, setDevOtp] = useState('');
  const [step, setStep] = useState('phone');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  const sendOtp = async (e) => {
    e.preventDefault();
    setError('');
    setBusy(true);
    try {
      const res = await apiRequest('/auth/otp/send', {
        method: 'POST',
        body: JSON.stringify({ phone })
      });
      setDevOtp(res.dev_otp || '');
      setOtp(res.dev_otp || '');
      setStep('otp');
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  const verifyOtp = async (e) => {
    e.preventDefault();
    setError('');
    setBusy(true);
    try {
      const res = await apiRequest('/auth/otp/verify', {
        method: 'POST',
        body: JSON.stringify({ phone, code: otp })
      });
      setStoredToken(res.token);
      onAuthenticated(res.user);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  const loginDemo = async (role) => {
    setError('');
    setBusy(true);
    try {
      const res = await apiRequest('/auth/demo-login', {
        method: 'POST',
        body: JSON.stringify({ role })
      });
      setStoredToken(res.token);
      onAuthenticated(res.user);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="mx-auto max-w-4xl space-y-4 py-4">
      {/* Real Editorial Hero Banner */}
      <div className="relative overflow-hidden rounded-3xl border border-stone-200 bg-stone-900 shadow-lg">
        <img
          src={HERO_BANNER_URL}
          alt="Fresh Indian student tiffin boxes"
          className="h-56 w-full object-cover object-center opacity-80 sm:h-64"
        />
        <div className="absolute inset-0 bg-gradient-to-r from-stone-950/90 via-stone-900/65 to-transparent" />
        <div className="absolute inset-0 flex flex-col justify-center p-6 sm:max-w-lg sm:p-8">
          <Badge tone="orange" className="w-fit">Swiggy Food for Thought 2.0 · Concept</Badge>
          <h1 className="mt-2.5 text-2xl font-extrabold tracking-tight text-white sm:text-3xl">
            Campus Meal Pass
          </h1>
          <p className="mt-1.5 text-xs leading-relaxed text-stone-200 sm:text-sm">
            Homestyle cloud-kitchen subscriptions built for college life — skip before 9 PM IST for exact credit back, pause during exams, and help kitchens waste less food.
          </p>
        </div>
      </div>

      <div className="grid gap-4 md:grid-cols-2">

      <Card className="space-y-3">
        <h2 className="text-sm font-bold text-slate-900">One-click demo login</h2>
        <div className="grid grid-cols-2 gap-2">
          {DEMO_ROLES.map(({ role, label, sub, icon: Icon }) => (
            <button
              key={role}
              type="button"
              disabled={busy}
              onClick={() => loginDemo(role)}
              className="flex flex-col items-start gap-1 rounded-xl border border-stone-200 bg-stone-50 p-3 text-left transition hover:border-brand hover:bg-brand-soft/60 disabled:opacity-50"
            >
              <Icon className="h-4 w-4 text-brand-dark" />
              <span className="text-sm font-bold text-slate-900">{label}</span>
              <span className="text-[11px] text-slate-500">{sub}</span>
            </button>
          ))}
        </div>
      </Card>

      <Card className="space-y-3">
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-bold text-slate-900">Student Phone OTP Sign-In</h2>
          <Badge tone="amber">Dev mode OTP</Badge>
        </div>

        {step === 'phone' ? (
          <form onSubmit={sendOtp} className="space-y-3">
            <label className="block text-xs font-semibold text-slate-600">
              Mobile number (+91)
              <input
                value={phone}
                onChange={(e) => setPhone(e.target.value.replace(/\D/g, '').slice(0, 10))}
                className="mt-1 w-full rounded-xl border border-stone-300 bg-stone-50 px-3 py-2.5 text-sm font-semibold focus:border-brand focus:outline-none"
                placeholder="9876543210"
              />
            </label>
            <Button type="submit" disabled={busy} className="w-full">
              Send OTP
            </Button>
          </form>
        ) : (
          <form onSubmit={verifyOtp} className="space-y-3">
            {devOtp && (
              <p className="rounded-lg bg-emerald-50 px-3 py-2 text-xs text-emerald-800">
                Dev OTP (no SMS sent): <strong className="tabular-nums">{devOtp}</strong>
              </p>
            )}
            <label className="block text-xs font-semibold text-slate-600">
              Enter 4-digit OTP
              <input
                value={otp}
                onChange={(e) => setOtp(e.target.value.replace(/\D/g, '').slice(0, 4))}
                className="mt-1 w-full rounded-xl border border-stone-300 bg-stone-50 px-3 py-2.5 text-center text-lg font-bold tracking-widest focus:border-brand focus:outline-none"
                placeholder="4829"
              />
            </label>
            <div className="flex gap-2">
              <Button variant="secondary" onClick={() => setStep('phone')} className="flex-1">
                Back
              </Button>
              <Button type="submit" disabled={busy} className="flex-1">
                Verify &amp; Enter
              </Button>
            </div>
          </form>
        )}

        {error && <p className="text-xs font-semibold text-red-600">{error}</p>}
      </Card>
      </div>
    </div>
  );
}
