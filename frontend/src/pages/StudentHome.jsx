import { useEffect, useState } from 'react';
import { CheckCircle2, Search, Sparkles, Upload } from 'lucide-react';
import Badge from '../components/Badge';
import Button from '../components/Button';
import Card from '../components/Card';
import KitchenCard from '../components/KitchenCard';
import StudentSpecials from '../components/StudentSpecials';
import { apiRequest } from '../lib/api';
import { getKitchenPhoto, HERO_BANNER_URL } from '../lib/media';

export default function StudentHome({ user, onUserUpdate, onSelectKitchen }) {
  const [query, setQuery] = useState('');
  const [vegOnly, setVegOnly] = useState(false);
  const [mealFilter, setMealFilter] = useState('');
  const [kitchens, setKitchens] = useState([]);
  const [searchEngine, setSearchEngine] = useState('');
  const [fallbackMsg, setFallbackMsg] = useState('');
  const [autocomplete, setAutocomplete] = useState([]);

  const [recQuery, setRecQuery] = useState('something light and South Indian');
  const [recs, setRecs] = useState([]);
  const [recEngine, setRecEngine] = useState('');
  const [recFallback, setRecFallback] = useState('');

  // Student verification controls
  const [email, setEmail] = useState(user.email || 'aarav@am.students.amrita.edu');
  const [emailOtp, setEmailOtp] = useState('');
  const [devEmailOtp, setDevEmailOtp] = useState('');
  const [verMsg, setVerMsg] = useState('');
  const [verSkipped, setVerSkipped] = useState(false);

  const loadKitchens = async () => {
    const params = new URLSearchParams();
    if (query.trim()) params.set('q', query.trim());
    if (vegOnly) params.set('veg_only', 'true');
    if (mealFilter) params.set('meal_type', mealFilter);
    const res = await apiRequest(`/student/kitchens?${params.toString()}`);
    setKitchens(res.kitchens || []);
    setSearchEngine(res.engine || '');
    setFallbackMsg(res.fallback_message || '');
    setAutocomplete(res.autocomplete || []);
  };

  const loadRecs = async (qText = recQuery) => {
    const params = new URLSearchParams({ q: qText, veg_only: String(vegOnly) });
    const res = await apiRequest(`/student/recommendations?${params.toString()}`);
    setRecs(res.items || []);
    setRecEngine(res.engine || '');
    setRecFallback(res.fallback_message || '');
  };

  useEffect(() => {
    loadKitchens().catch(() => {});
  }, [query, vegOnly, mealFilter]);

  useEffect(() => {
    loadRecs().catch(() => {});
  }, [vegOnly]);

  const sendEmailOtp = async () => {
    setVerMsg('');
    try {
      const res = await apiRequest('/auth/student/email/send', {
        method: 'POST',
        body: JSON.stringify({ email })
      });
      setDevEmailOtp(res.dev_otp || '');
      setEmailOtp(res.dev_otp || '');
      setVerMsg(`OTP issued (dev code: ${res.dev_otp}).`);
    } catch (err) {
      setVerMsg(err.message);
    }
  };

  const verifyEmailOtp = async () => {
    setVerMsg('');
    try {
      const res = await apiRequest('/auth/student/email/verify', {
        method: 'POST',
        body: JSON.stringify({ email, code: emailOtp })
      });
      onUserUpdate(res.user);
      setVerMsg(res.message);
    } catch (err) {
      setVerMsg(err.message);
    }
  };

  const handleIdUpload = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const fd = new FormData();
    fd.append('file', file);
    try {
      const res = await apiRequest('/auth/student/id-upload', { method: 'POST', body: fd });
      setVerMsg(res.message);
    } catch (err) {
      setVerMsg(err.message);
    }
  };

  return (
    <div className="space-y-4">
      {/* Compact Hero Banner */}
      <div className="relative overflow-hidden rounded-2xl border border-stone-200 bg-stone-900 shadow-sm">
        <img src={HERO_BANNER_URL} alt="Campus tiffin boxes" className="h-32 w-full object-cover opacity-75 sm:h-40" />
        <div className="absolute inset-0 bg-gradient-to-r from-stone-950/90 via-stone-900/60 to-transparent" />
        <div className="absolute inset-0 flex flex-col justify-center px-5">
          <Badge tone="orange" className="w-fit text-[10px]">Amrita Campus · Early Preview</Badge>
          <h1 className="mt-1 text-lg font-extrabold text-white sm:text-2xl">
            Good food on a student budget
          </h1>
          <p className="text-xs text-stone-200">Verified kitchens · Skip before 9 PM IST · Instant exact-price credits</p>
        </div>
      </div>

      {/* Student Verification Banner */}
      {user.is_student_verified ? (
        <Card className="flex items-center justify-between gap-2 border-emerald-200 bg-emerald-50">
          <div className="flex items-center gap-2 text-sm font-semibold text-emerald-900">
            <CheckCircle2 className="h-4 w-4 text-emerald-700" />
            Verified student ({user.email}) — 10% discount active on all plans
          </div>
          <Badge tone="green">Verified</Badge>
        </Card>
      ) : !verSkipped ? (
        <Card className="space-y-3 border-brand/30 bg-brand-soft/40">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-sm font-bold text-slate-900">Verify as a student for 10% off</h2>
              <p className="text-xs text-slate-600">Use college email OTP (.edu / .edu.in / .ac.in) or upload ID card for admin approval.</p>
            </div>
            <Button variant="ghost" onClick={() => setVerSkipped(true)} className="text-xs">
              Skip for now
            </Button>
          </div>
          <div className="flex flex-col gap-2 sm:flex-row">
            <input
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="flex-1 rounded-xl border border-stone-300 bg-white px-3 py-2 text-xs font-medium focus:border-brand focus:outline-none"
              placeholder="name@college.edu"
            />
            <Button variant="secondary" onClick={sendEmailOtp} className="text-xs">
              Send Email OTP
            </Button>
            {devEmailOtp && (
              <>
                <input
                  value={emailOtp}
                  onChange={(e) => setEmailOtp(e.target.value)}
                  className="w-24 rounded-xl border border-stone-300 bg-white px-3 py-2 text-center text-xs font-bold tracking-widest"
                  placeholder="OTP"
                />
                <Button onClick={verifyEmailOtp} className="text-xs">
                  Verify
                </Button>
              </>
            )}
          </div>
          <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
            <label className="inline-flex cursor-pointer items-center gap-1.5 font-semibold text-brand-dark hover:underline">
              <Upload className="h-3.5 w-3.5" />
              Or upload ID card for admin review
              <input type="file" accept="image/*,.pdf" onChange={handleIdUpload} className="hidden" />
            </label>
            {verMsg && <span className="font-medium text-emerald-800">{verMsg}</span>}
          </div>
        </Card>
      ) : null}

      {/* Search & Filters (Elasticsearch) */}
      <Card className="space-y-3">
        <div className="relative">
          <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
          <input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search verified kitchens or dishes (e.g. dosa, rajma, millet)..."
            className="w-full rounded-xl border border-stone-300 bg-stone-50 py-2 pl-9 pr-3 text-sm focus:border-brand focus:outline-none"
          />
        </div>
        {autocomplete.length > 0 && query.trim().length >= 2 && (
          <div className="flex flex-wrap gap-1.5 text-xs">
            {autocomplete.map((s) => (
              <button
                key={s}
                type="button"
                onClick={() => setQuery(s)}
                className="rounded-full border border-stone-200 bg-white px-2.5 py-0.5 text-slate-700 hover:border-brand"
              >
                {s}
              </button>
            ))}
          </div>
        )}
        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => setVegOnly((v) => !v)}
            className={`rounded-full border px-3 py-1 text-xs font-semibold ${
              vegOnly ? 'border-veg bg-emerald-50 text-emerald-800' : 'border-stone-200 bg-white text-slate-600'
            }`}
          >
            Pure Veg
          </button>
          {['breakfast', 'lunch', 'dinner'].map((mt) => (
            <button
              key={mt}
              type="button"
              onClick={() => setMealFilter((prev) => (prev === mt ? '' : mt))}
              className={`rounded-full border px-3 py-1 text-xs font-semibold capitalize ${
                mealFilter === mt ? 'border-brand bg-brand-soft text-brand-dark' : 'border-stone-200 bg-white text-slate-600'
              }`}
            >
              {mt}
            </button>
          ))}
          <Badge tone="slate" className="ml-auto text-[11px]">
            Engine: {searchEngine || 'loading'}
          </Badge>
        </div>
        {fallbackMsg && <p className="text-[11px] text-amber-800">{fallbackMsg}</p>}
      </Card>

      {/* Student Specials: Savings Estimator, Exam-Light Quick Picks, Referral */}
      <StudentSpecials
        user={user}
        onQuickFilter={(term) => {
          setRecQuery(term === 'light' ? 'something light and South Indian' : term === 'millet' ? 'high protein millet paneer' : 'steamed idli breakfast');
          loadRecs(term === 'light' ? 'something light and South Indian' : term === 'millet' ? 'high protein millet paneer' : 'steamed idli breakfast');
        }}
      />

      {/* Verified Kitchens Grid */}
      <div className="space-y-2">
        <div className="flex items-center justify-between">
          <h2 className="text-base font-bold text-slate-900">Verified kitchens near campus</h2>
          <Badge tone="slate">Sample data · {kitchens.length} shown</Badge>
        </div>
        <div className="grid gap-3 md:grid-cols-2">
          {kitchens.map((k) => (
            <KitchenCard key={k.id} kitchen={k} onSelect={onSelectKitchen} />
          ))}
        </div>
      </div>

      {/* Semantic Recommendations (Qdrant + FastEmbed) */}
      <Card className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="flex items-center gap-1.5 text-sm font-bold text-slate-900">
            <Sparkles className="h-4 w-4 text-brand-dark" />
            Smart dish recommendations
          </h2>
          <Badge tone="slate" className="text-[11px]">{recEngine || 'qdrant'}</Badge>
        </div>
        <div className="flex gap-2">
          <input
            value={recQuery}
            onChange={(e) => setRecQuery(e.target.value)}
            className="flex-1 rounded-xl border border-stone-300 bg-stone-50 px-3 py-2 text-xs focus:border-brand focus:outline-none"
            placeholder='Try: "something light and South Indian"'
          />
          <Button variant="secondary" onClick={() => loadRecs(recQuery)} className="text-xs">
            Find
          </Button>
        </div>
        {recFallback && <p className="text-[11px] text-amber-800">{recFallback}</p>}
        <div className="grid gap-2 sm:grid-cols-2 md:grid-cols-3">
          {recs.map((dish) => (
            <button
              key={dish.id}
              type="button"
              onClick={() => onSelectKitchen(dish.kitchen_id)}
              className="flex items-center gap-2.5 rounded-xl border border-stone-200 bg-stone-50 p-2 text-left transition hover:border-brand"
            >
              <img
                src={getKitchenPhoto(dish.kitchen_id)}
                alt={dish.name}
                className="h-12 w-12 shrink-0 rounded-lg object-cover"
              />
              <div className="min-w-0 flex-1">
                <div className="flex items-center justify-between gap-1">
                  <span className="truncate text-xs font-bold text-slate-900">{dish.name}</span>
                  <Badge tone={dish.is_nonveg ? 'red' : 'green'} className="px-1.5 py-0 text-[10px]">
                    {dish.is_nonveg ? 'NV' : 'V'}
                  </Badge>
                </div>
                <p className="mt-0.5 truncate text-[11px] text-slate-600">{dish.kitchen_name} · {dish.day} {dish.meal_type}</p>
              </div>
            </button>
          ))}
        </div>
      </Card>
    </div>
  );
}
