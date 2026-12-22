import { ShieldCheck } from 'lucide-react';
import Badge from './Badge';
import Card from './Card';

export default function HandoverCode({ code }) {
  return (
    <Card className="bg-brand-soft/60 border-brand/30 flex items-center justify-between gap-3">
      <div>
        <div className="flex items-center gap-1.5 text-xs font-semibold text-brand-dark">
          <ShieldCheck className="h-4 w-4" />
          4-digit handover code
        </div>
        <p className="mt-0.5 text-xs text-slate-600">Share with your delivery partner at the drop point.</p>
      </div>
      <Badge tone="orange" className="text-lg font-extrabold tracking-widest px-3.5 py-1.5 tabular-nums">
        {code}
      </Badge>
    </Card>
  );
}
