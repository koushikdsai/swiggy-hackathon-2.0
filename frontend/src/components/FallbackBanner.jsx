import { AlertTriangle } from 'lucide-react';

export default function FallbackBanner({ fallbackServices = [] }) {
  if (!fallbackServices || fallbackServices.length === 0) return null;
  return (
    <div className="mx-auto mb-3 flex max-w-6xl items-start gap-2 rounded-xl border border-amber-300 bg-amber-50 px-3 py-2 text-xs text-amber-900">
      <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" />
      <div>
        <strong>Fallback mode active:</strong> {fallbackServices.join(', ')}. Core flow (subscribe, skip, credit ledger, live forecast) continues normally. See Admin → System status for live adapter details.
      </div>
    </div>
  );
}
