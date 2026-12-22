import { useEffect, useState } from 'react';
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { Database, RefreshCw } from 'lucide-react';
import Badge from '../components/Badge';
import Button from '../components/Button';
import Card from '../components/Card';
import McpActivityPanel from '../components/McpActivityPanel';
import { apiRequest } from '../lib/api';
import { formatPaise } from '../lib/format';

export default function AdminDashboard({ onResetDemo }) {
  const [queues, setQueues] = useState({ kitchens: [], student_verifications: [], complaints: [] });
  const [metrics, setMetrics] = useState(null);
  const [sys, setSys] = useState({ databases: [] });
  const [integrations, setIntegrations] = useState([]);
  const [msg, setMsg] = useState('');

  const load = async () => {
    const [qRes, mRes, sRes, iRes] = await Promise.all([
      apiRequest('/admin/queues'),
      apiRequest('/admin/metrics'),
      apiRequest('/admin/system-status'),
      apiRequest('/admin/integrations')
    ]);
    setQueues(qRes);
    setMetrics(mRes);
    setSys(sRes);
    setIntegrations(iRes.integrations || []);
  };

  useEffect(() => {
    load().catch(() => {});
  }, []);

  const decideKitchen = async (id, decision) => {
    await apiRequest(`/admin/kitchens/${id}/review`, {
      method: 'POST',
      body: JSON.stringify({ decision })
    });
    setMsg(`Kitchen ${id} marked ${decision}.`);
    await load();
  };

  const decideVerification = async (id, decision) => {
    await apiRequest(`/admin/verifications/${id}/review`, {
      method: 'POST',
      body: JSON.stringify({ decision })
    });
    setMsg(`Student verification marked ${decision}.`);
    await load();
  };

  const resolveComplaint = async (id, refundPaise) => {
    await apiRequest(`/admin/complaints/${id}/resolve`, {
      method: 'POST',
      body: JSON.stringify({ refund_paise: refundPaise, note: refundPaise > 0 ? 'Partial credit refund issued' : 'Closed after review' })
    });
    setMsg(`Complaint ${id} resolved.`);
    await load();
  };

  return (
    <div className="space-y-4">
      <Card className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-lg font-extrabold text-slate-900">Swiggy Campus Team — Admin &amp; System Status</h1>
          <p className="text-xs text-slate-600">Approvals, complaints, pilot metrics, and live health across all 6 databases.</p>
        </div>
        <div className="flex gap-2">
          <Button variant="secondary" onClick={load} className="text-xs">
            <RefreshCw className="h-3.5 w-3.5" /> Refresh
          </Button>
          <Button variant="danger" onClick={onResetDemo} className="text-xs">
            Reset Demo
          </Button>
        </div>
      </Card>

      {msg && <p className="rounded-xl bg-brand-soft px-3 py-2 text-xs font-semibold text-brand-dark">{msg}</p>}

      {/* System Status (6 Databases) */}
      <Card className="space-y-3">
        <div className="flex items-center justify-between">
          <h2 className="flex items-center gap-1.5 text-sm font-bold text-slate-900">
            <Database className="h-4 w-4 text-brand-dark" />
            6-Database Architecture Health
          </h2>
          <Badge tone={sys.overall === 'healthy' ? 'green' : sys.overall === 'unhealthy' ? 'red' : 'amber'}>
            {sys.overall || 'checking'}
          </Badge>
        </div>
        <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
          {(sys.databases || []).map((db) => (
            <div key={db.name} className="rounded-xl border border-stone-200 bg-stone-50 p-3 text-xs">
              <div className="flex items-center justify-between gap-1">
                <span className="font-bold text-slate-900">{db.name}</span>
                <Badge tone={db.status === 'connected' ? 'green' : db.status === 'fallback' ? 'amber' : 'red'}>
                  {db.status}
                </Badge>
              </div>
              <p className="mt-1 text-[11px] text-slate-600">{db.role}</p>
              <p className="mt-1 text-[10px] text-slate-500">mode: {db.mode} · {db.latency_ms} ms</p>
            </div>
          ))}
        </div>
      </Card>

      {/* Metrics Dashboard */}
      {metrics && (
        <>
          <div className="grid grid-cols-2 gap-3 md:grid-cols-5">
            {[
              { label: 'Plan renewal', val: `${metrics.kpis.plan_renewal_rate_pct}%` },
              { label: 'Skip rate', val: `${metrics.kpis.skip_rate_pct}%` },
              { label: 'On-time delivery', val: `${metrics.kpis.on_time_delivery_pct}%` },
              { label: 'Waste / 100 meals', val: metrics.kpis.meals_wasted_per_100 },
              { label: 'Avg rating', val: `${metrics.kpis.avg_rating} ★` }
            ].map((k) => (
              <Card key={k.label} className="text-center">
                <div className="text-[11px] font-semibold text-slate-500">{k.label}</div>
                <div className="mt-1 text-2xl font-extrabold tabular-nums text-slate-900">{k.val}</div>
              </Card>
            ))}
          </div>

          <Card className="space-y-2">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-bold text-slate-900">Orders vs. Skipped by Kitchen (Sample data)</h2>
              <Badge tone="slate">Outbox processed: {metrics.kpis.outbox_processed}</Badge>
            </div>
            <div className="h-56 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={metrics.by_kitchen}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E7E5E4" />
                  <XAxis dataKey="kitchen" tick={{ fontSize: 12 }} />
                  <YAxis tick={{ fontSize: 12 }} />
                  <Tooltip />
                  <Bar dataKey="orders" fill="#FC8019" name="Cooked orders" />
                  <Bar dataKey="skipped" fill="#64748B" name="Skipped" />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </Card>
        </>
      )}

      {/* Approval Queues */}
      <div className="grid gap-4 lg:grid-cols-2">
        <Card className="space-y-2">
          <h2 className="text-sm font-bold text-slate-900">Kitchen Onboarding Approvals</h2>
          <div className="space-y-2">
            {queues.kitchens.map((k) => (
              <div key={k.id} className="flex flex-wrap items-center justify-between gap-2 rounded-xl bg-stone-50 p-2.5 text-xs">
                <div>
                  <div className="font-bold text-slate-900">{k.name}</div>
                  <div className="text-[11px] text-slate-500">FSSAI {k.fssai_number} · Bank {k.bank_account_masked}</div>
                </div>
                <div className="flex items-center gap-1.5">
                  <Badge tone={k.onboarding_status === 'verified' ? 'green' : k.onboarding_status === 'rejected' ? 'red' : 'amber'}>
                    {k.onboarding_status}
                  </Badge>
                  {k.onboarding_status !== 'verified' && (
                    <Button variant="confirm" onClick={() => decideKitchen(k.id, 'verified')} className="px-2.5 py-1 text-[11px]">
                      Approve
                    </Button>
                  )}
                </div>
              </div>
            ))}
          </div>
        </Card>

        <Card className="space-y-2">
          <h2 className="text-sm font-bold text-slate-900">Student ID Verifications &amp; Complaints</h2>
          <div className="space-y-2">
            {queues.student_verifications.map((v) => (
              <div key={v.id} className="flex items-center justify-between gap-2 rounded-xl bg-stone-50 p-2.5 text-xs">
                <div>
                  <div className="font-bold text-slate-900">{v.student_name} ({v.method})</div>
                  <div className="text-[11px] text-slate-500">{v.id_card_filename || v.college_email}</div>
                </div>
                <div className="flex items-center gap-1.5">
                  <Badge tone={v.status === 'verified' ? 'green' : 'amber'}>{v.status}</Badge>
                  {v.status === 'pending' && (
                    <Button variant="confirm" onClick={() => decideVerification(v.id, 'verified')} className="px-2.5 py-1 text-[11px]">
                      Approve
                    </Button>
                  )}
                </div>
              </div>
            ))}
            {queues.complaints.map((c) => (
              <div key={c.id} className="flex items-center justify-between gap-2 rounded-xl bg-stone-50 p-2.5 text-xs">
                <div>
                  <div className="font-bold text-slate-900">{c.category} — {c.student_name}</div>
                  <div className="text-[11px] text-slate-600">{c.description}</div>
                </div>
                <div className="flex items-center gap-1.5">
                  {c.status === 'open' ? (
                    <Button variant="secondary" onClick={() => resolveComplaint(c.id, 8000)} className="px-2.5 py-1 text-[11px]">
                      Refund ₹80
                    </Button>
                  ) : (
                    <Badge tone="green">{c.status} {c.refund_paise > 0 ? formatPaise(c.refund_paise) : ''}</Badge>
                  )}
                </div>
              </div>
            ))}
          </div>
        </Card>
      </div>

      {/* Optional API Keys & External Integrations */}
      <Card className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-sm font-bold text-slate-900">API Keys &amp; External Integrations (.env slots)</h2>
          <Badge tone="slate">Secrets never exposed in API/UI</Badge>
        </div>
        <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
          {integrations.map((it) => (
            <div key={it.key} className="rounded-xl border border-stone-200 bg-stone-50 p-3 text-xs">
              <div className="flex items-center justify-between gap-1">
                <span className="font-bold text-slate-900">{it.service}</span>
                <Badge tone={it.configured ? 'green' : 'amber'}>
                  {it.configured ? it.mode : 'mock'}
                </Badge>
              </div>
              <p className="mt-1 font-mono text-[10px] text-slate-500">{it.key}</p>
              <p className="mt-1 text-[11px] text-slate-600">{it.purpose}</p>
            </div>
          ))}
        </div>
      </Card>

      <McpActivityPanel />
    </div>
  );
}
