const BASE = import.meta.env.BASE_URL || '/';

const KITCHEN_PHOTOS = {
  kit_annapurna: `${BASE}images/kitchen-annapurna.jpg`,
  kit_dakshin: `${BASE}images/kitchen-dakshin.jpg`,
  kit_rasoi: `${BASE}images/kitchen-rasoi.jpg`,
  kit_millet: `${BASE}images/kitchen-millet.jpg`,
  kit_coastal_pending: `${BASE}images/kitchen-malabar.jpg`
};

export const HERO_BANNER_URL = `${BASE}images/hero-campus-banner.jpg`;

export function getKitchenPhoto(kitchenId) {
  return KITCHEN_PHOTOS[kitchenId] || `${BASE}images/kitchen-annapurna.jpg`;
}
