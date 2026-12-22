const TONES = {
  orange: 'bg-brand-soft text-brand-dark border border-brand/30',
  green: 'bg-emerald-50 text-emerald-800 border border-emerald-200',
  red: 'bg-red-50 text-red-700 border border-red-200',
  amber: 'bg-amber-50 text-amber-800 border border-amber-200',
  slate: 'bg-slate-100 text-slate-700 border border-slate-200'
};

export default function Badge({ children, tone = 'slate', className = '' }) {
  return (
    <span className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-semibold ${TONES[tone] || TONES.slate} ${className}`}>
      {children}
    </span>
  );
}
