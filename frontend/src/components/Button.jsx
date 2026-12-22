const VARIANTS = {
  primary: 'bg-brand text-stone-950 hover:bg-orange-500 shadow-sm',
  secondary: 'bg-stone-100 text-slate-900 border border-stone-300 hover:bg-stone-200',
  confirm: 'bg-veg text-white hover:bg-emerald-800',
  danger: 'bg-nonveg text-white hover:bg-red-800',
  ghost: 'text-slate-600 hover:bg-stone-100'
};

export default function Button({
  children,
  variant = 'primary',
  className = '',
  disabled = false,
  type = 'button',
  onClick
}) {
  return (
    <button
      type={type}
      disabled={disabled}
      onClick={onClick}
      className={`inline-flex items-center justify-center gap-1.5 rounded-xl px-4 py-2.5 text-sm font-semibold transition active:scale-[0.98] disabled:cursor-not-allowed disabled:opacity-50 ${VARIANTS[variant] || VARIANTS.primary} ${className}`}
    >
      {children}
    </button>
  );
}
