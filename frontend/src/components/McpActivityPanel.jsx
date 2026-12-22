import { useEffect, useState } from 'react';
import { Bot, CheckCircle2, Play, ShieldAlert } from 'lucide-react';
import Badge from './Badge';
import Button from './Button';
import Card from './Card';
import { apiRequest } from '../lib/api';

export default function McpActivityPanel({ mealSlotId = null }) {
  const [data, setData] = useState({ active_provider: 'mock', logs: [], real_orders_enabled: false });
  const [running, setRunning] = useState(false);
  const [msg, setMsg] = useState('');

  const load = async () => {
    try {
      const res = await apiRequest('/mcp/activity');
      setData(res);
    } catch {
      // ignore if unauthenticated
    }
  };

  useEffect(() => {
    load();
  }, []);

  const runFlow = async (userConfirmed) => {
    setRunning(true);
    setMsg('');
    try {
      const res = await apiRequest('/mcp/run-flow', {
        method: 'POST',
        body: JSON.stringify({ meal_slot_id: mealSlotId, user_confirmed: userConfirmed })
      });
      setMsg(
        userConfirmed
          ? `Executed ${res.steps.length} MCP steps via ${res.provider} (${res.is_simulated ? 'Simulated' : 'Real'}).`
          : `Paused at place_food_order — explicit user confirmation required before ordering.`
      );
      await load();
    } catch (err) {
      setMsg(err.message);
    } finally {
      setRunning(false);
    }
  };

  return (
    <Card className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="flex items-center gap-1.5 text-sm font-bold text-slate-900">
            <Bot className="h-4 w-4 text-brand-dark" />
            Swiggy Food MCP Activity
          </h3>
          <p className="text-xs text-slate-600">
            Provider: <strong>{data.active_provider}</strong> · Endpoint: <code>{data.swiggy_mcp_endpoint || 'https://mcp.swiggy.com/food'}</code>
          </p>
        </div>
        <Badge tone={data.real_orders_enabled ? 'red' : 'amber'}>
          {data.real_orders_enabled ? 'Real orders enabled' : 'Simulated (Demo Mode)'}
        </Badge>
      </div>

      <div className="flex flex-wrap gap-2">
        <Button variant="secondary" disabled={running} onClick={() => runFlow(false)} className="text-xs">
          <ShieldAlert className="h-3.5 w-3.5" />
          Dry-run (Test Safety Gate)
        </Button>
        <Button disabled={running} onClick={() => runFlow(true)} className="text-xs">
          <Play className="h-3.5 w-3.5" />
          Confirm &amp; Run 8-Step MCP Flow
        </Button>
      </div>

      {msg && (
        <p className="rounded-lg bg-brand-soft px-3 py-2 text-xs font-medium text-brand-dark">{msg}</p>
      )}

      <div className="max-h-80 space-y-2 overflow-y-auto pr-1">
        {(data.logs || []).map((log) => (
          <div key={log.id} className="rounded-xl border border-stone-200 bg-stone-50 p-2.5 text-xs">
            <div className="flex flex-wrap items-center justify-between gap-1">
              <span className="inline-flex items-center gap-1.5 font-mono font-bold text-slate-900">
                <CheckCircle2 className={`h-3.5 w-3.5 ${log.status === 'ok' ? 'text-emerald-600' : 'text-amber-600'}`} />
                {log.tool_name}
              </span>
              <div className="flex items-center gap-1">
                <Badge tone={log.is_simulated ? 'amber' : 'green'}>
                  {log.is_simulated ? 'Simulated' : 'Real'}
                </Badge>
                <Badge tone={log.status === 'ok' ? 'green' : log.status === 'awaiting_confirmation' ? 'orange' : 'red'}>
                  {log.status}
                </Badge>
              </div>
            </div>
            <p className="mt-1 truncate text-[11px] text-slate-500">
              req: {JSON.stringify(log.request)}
            </p>
          </div>
        ))}
      </div>
    </Card>
  );
}
