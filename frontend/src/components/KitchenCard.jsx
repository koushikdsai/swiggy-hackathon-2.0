import { MapPin, ShieldCheck, Star } from 'lucide-react';
import Badge from './Badge';
import Card from './Card';
import { formatPaise } from '../lib/format';

export default function KitchenCard({ kitchen, onSelect }) {
  return (
    <button type="button" onClick={() => onSelect(kitchen.id)} className="w-full text-left">
      <Card className="transition hover:border-brand">
        <div className="flex items-start justify-between gap-2">
          <div>
            <h3 className="text-base font-bold text-slate-900">{kitchen.name}</h3>
            <p className="mt-0.5 text-xs text-slate-600">{kitchen.tagline}</p>
          </div>
          <Badge tone={kitchen.is_pure_veg ? 'green' : 'amber'}>
            {kitchen.is_pure_veg ? 'Pure Veg' : 'Veg + Non-veg'}
          </Badge>
        </div>

        <div className="mt-3 flex flex-wrap items-center gap-2 text-xs text-slate-600">
          <span className="inline-flex items-center gap-1 font-semibold text-slate-900">
            <Star className="h-3.5 w-3.5 fill-brand text-brand" />
            {kitchen.avg_rating?.toFixed(1) || '4.5'} ({kitchen.total_ratings})
          </span>
          <span className="inline-flex items-center gap-1">
            <MapPin className="h-3.5 w-3.5 text-slate-400" />
            {kitchen.distance_km} km
          </span>
          <span className="inline-flex items-center gap-1 text-emerald-700">
            <ShieldCheck className="h-3.5 w-3.5" />
            {kitchen.hygiene_rating}
          </span>
        </div>

        <div className="mt-3 flex items-center justify-between border-t border-stone-100 pt-2.5 text-xs">
          <div className="flex flex-wrap gap-1">
            {(kitchen.cuisine_tags || []).slice(0, 3).map((tag) => (
              <span key={tag} className="rounded-md bg-stone-100 px-2 py-0.5 font-medium text-slate-600">
                {tag}
              </span>
            ))}
          </div>
          <span className="font-semibold text-brand-dark">
            From {formatPaise(kitchen.min_meal_paise)}/meal
          </span>
        </div>
      </Card>
    </button>
  );
}
