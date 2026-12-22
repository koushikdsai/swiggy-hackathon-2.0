import { useMemo, useState } from 'react';
import { QrCode, ShieldCheck } from 'lucide-react';
import Badge from './Badge';
import Card from './Card';

function buildDeterministicQrRects(seedText) {
  const size = 21;
  const grid = Array.from({ length: size }, () => Array(size).fill(false));
  const reserved = Array.from({ length: size }, () => Array(size).fill(false));

  const placeFinder = (r0, c0) => {
    for (let r = -1; r <= 7; r++) {
      for (let c = -1; c <= 7; c++) {
        const rr = r0 + r;
        const cc = c0 + c;
        if (rr < 0 || cc < 0 || rr >= size || cc >= size) continue;
        reserved[rr][cc] = true;
        if (r >= 0 && r <= 6 && c >= 0 && c <= 6) {
          const border = r === 0 || r === 6 || c === 0 || c === 6;
          const center = r >= 2 && r <= 4 && c >= 2 && c <= 4;
          grid[rr][cc] = border || center;
        }
      }
    }
  };
  placeFinder(0, 0);
  placeFinder(0, size - 7);
  placeFinder(size - 7, 0);

  let seed = 2166136261;
  for (let i = 0; i < seedText.length; i++) {
    seed ^= seedText.charCodeAt(i);
    seed = Math.imul(seed, 16777619);
  }
  for (let r = 0; r < size; r++) {
    for (let c = 0; c < size; c++) {
      if (reserved[r][c]) continue;
      seed ^= r * 37 + c * 17;
      seed = Math.imul(seed, 1664525) + 1013904223;
      grid[r][c] = ((seed >>> 24) & 1) === 1;
    }
  }
  const rects = [];
  for (let r = 0; r < size; r++) {
    for (let c = 0; c < size; c++) {
      if (grid[r][c]) rects.push({ x: 6 + c * 6, y: 6 + r * 6 });
    }
  }
  return rects;
}

export default function DigitalPassCard({ user, sub, handoverCode }) {
  const [showQr, setShowQr] = useState(false);
  const passId = `CMP-2026-${(user?.phone || '3210').slice(-4)}`;
  const rects = useMemo(() => buildDeterministicQrRects(`${passId}|${sub?.drop_point}|${handoverCode}`), [passId, sub?.drop_point, handoverCode]);

  return (
    <Card className="space-y-3 border-stone-800 bg-gradient-to-br from-stone-900 to-stone-800 text-white shadow-md">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <div className="text-[10px] font-bold uppercase tracking-widest text-brand">Digital Campus Pass</div>
          <div className="mt-0.5 text-lg font-extrabold">{user?.full_name}</div>
          <div className="text-xs text-stone-300">{sub?.drop_point} · {sub?.kitchen_name}</div>
        </div>
        <div className="text-right">
          <div className="text-[10px] font-semibold uppercase text-stone-400">Handover PIN</div>
          <div className="text-2xl font-extrabold tracking-widest text-brand tabular-nums">{handoverCode}</div>
        </div>
      </div>

      <div className="flex flex-wrap items-center justify-between gap-2 border-t border-white/15 pt-2.5 text-xs">
        <span className="inline-flex items-center gap-1.5 font-mono text-stone-200">
          <ShieldCheck className="h-3.5 w-3.5 text-emerald-400" />
          {passId}
        </span>
        <button
          type="button"
          onClick={() => setShowQr((v) => !v)}
          className="inline-flex items-center gap-1.5 rounded-lg bg-white/10 px-2.5 py-1 text-xs font-semibold text-white hover:bg-white/20"
        >
          <QrCode className="h-3.5 w-3.5" />
          {showQr ? 'Hide QR Pass' : 'Show QR Pass'}
        </button>
      </div>

      {showQr && (
        <div className="flex flex-col items-center gap-2 rounded-xl bg-white p-3 text-center text-slate-900">
          <svg width="138" height="138" viewBox="0 0 138 138" role="img" aria-label="Demo pass QR">
            {rects.map((r, i) => (
              <rect key={i} x={r.x} y={r.y} width="6" height="6" rx="1" fill="#1B1B22" />
            ))}
          </svg>
          <Badge tone="amber" className="text-[10px]">Demo pass QR — show at hostel counter</Badge>
        </div>
      )}
    </Card>
  );
}
