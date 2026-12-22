export default function NavTabs({ items, active, onChange }) {
  return (
    <div className="inline-flex flex-wrap gap-1 rounded-xl border border-stone-200 bg-surface-muted p-1">
      {items.map((item) => {
        const isActive = item.id === active;
        return (
          <button
            key={item.id}
            type="button"
            onClick={() => onChange(item.id)}
            className={`rounded-lg px-3 py-1.5 text-xs font-semibold transition sm:text-sm ${
              isActive
                ? 'bg-brand text-stone-950 shadow-sm'
                : 'text-slate-600 hover:bg-white hover:text-slate-900'
            }`}
          >
            {item.label}
          </button>
        );
      })}
    </div>
  );
}
