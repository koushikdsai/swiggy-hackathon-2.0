export default function Card({ children, className = '' }) {
  return (
    <div className={`rounded-2xl border border-stone-200 bg-surface-card p-4 shadow-sm ${className}`}>
      {children}
    </div>
  );
}
