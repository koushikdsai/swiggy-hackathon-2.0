/**
 * Browser-local demo API used ONLY when VITE_DEMO_STATIC="true"
 * (e.g. GitHub Pages static build without a Python backend).
 * Mirrors the FastAPI backend's exact integer-paise pricing, skip credits,
 * double-skip idempotency, pause extension, 8-step Swiggy MCP simulation,
 * verified-only kitchens, delivery handover check, and 6-DB status view.
 */

const DEMO_STORE_KEY = 'cmp_static_demo_v2';
const LIST_PRICE_PAISE = { breakfast: 5000, lunch: 8000, dinner: 8000 };
const NONVEG_SURCHARGE_PAISE = 2000;
const DURATIONS = {
  '7d': { key: '7d', label: '1 week', days: 7, discount_pct: 0 },
  '15d': { key: '15d', label: '15 days', days: 15, discount_pct: 5 },
  '30d': { key: '30d', label: '1 month', days: 30, discount_pct: 10 }
};
const SLOTS_TIME = {
  breakfast: '07:30 - 09:00 AM',
  lunch: '12:30 - 01:30 PM',
  dinner: '07:30 - 09:00 PM'
};

const listeners = new Set();
export function subscribeDemoForecast(kitchenId, cb) {
  const entry = { kitchenId, cb };
  listeners.add(entry);
  cb(computeForecast(loadDb(), kitchenId));
  return () => listeners.delete(entry);
}
function notifyForecast(db, kitchenId) {
  const payload = computeForecast(db, kitchenId);
  for (const l of listeners) {
    if (l.kitchenId === kitchenId || l.kitchenId === '*') l.cb(payload);
  }
}

function isoOffset(days) {
  const d = new Date();
  d.setDate(d.getDate() + days);
  return d.toISOString().slice(0, 10);
}

function roundHalfUp(n) {
  return Math.floor(n + 0.5);
}

function calcQuote(durationKey, mealTypes, isNonveg, isVerified) {
  const dur = DURATIONS[durationKey] || DURATIONS['15d'];
  const unique = ['breakfast', 'lunch', 'dinner'].filter((m) => mealTypes.includes(m));
  if (unique.length === 0) throw new Error('Select at least one meal type.');
  const perMealList = {};
  const perMealPaid = {};
  let grossPerDay = 0;
  let afterDurPerDay = 0;
  let paidPerDay = 0;
  for (const m of unique) {
    const base = LIST_PRICE_PAISE[m] + (isNonveg ? NONVEG_SURCHARGE_PAISE : 0);
    const afterDur = roundHalfUp((base * (100 - dur.discount_pct)) / 100);
    const paid = roundHalfUp((afterDur * (isVerified ? 90 : 100)) / 100);
    perMealList[m] = base;
    perMealPaid[m] = paid;
    grossPerDay += base;
    afterDurPerDay += afterDur;
    paidPerDay += paid;
  }
  return {
    duration_key: dur.key,
    duration_label: dur.label,
    days: dur.days,
    discount_pct: dur.discount_pct,
    meal_types: unique,
    is_nonveg: isNonveg,
    is_student_verified: isVerified,
    per_meal_list_paise: perMealList,
    per_meal_paid_paise: perMealPaid,
    gross_total_paise: grossPerDay * dur.days,
    duration_discount_paise: (grossPerDay - afterDurPerDay) * dur.days,
    student_discount_paise: (afterDurPerDay - paidPerDay) * dur.days,
    total_paid_paise: paidPerDay * dur.days,
    per_day_paid_paise: paidPerDay,
    pricing_label: 'Sample pricing'
  };
}

function makeSeedMenu(vegSpecial, nvSpecial) {
  return ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'].map((day, idx) => ({
    day,
    breakfast: { veg: idx % 2 === 0 ? 'Idli-sambar & chutney' : 'Poha & ginger chai', nonveg: 'Appam & egg roast', tags: ['light', 'south indian'] },
    lunch: { veg: idx === 0 ? vegSpecial : 'Dal tadka, rice, 2 rotis & curd', nonveg: idx === 0 ? nvSpecial : 'Homestyle chicken curry & rice', tags: ['comfort', 'protein'] },
    dinner: { veg: idx % 2 === 0 ? 'Paneer butter masala & 3 rotis' : 'Moong dal khichdi & salad', nonveg: 'Pepper chicken & 3 rotis', tags: ['comfort'] }
  }));
}

function buildSeedDb() {
  const tmr = isoOffset(1);
  return {
    otps: {},
    activeRole: 'student',
    users: {
      student: { id: 'usr_student_aarav', phone: '9876543210', full_name: 'Aarav Sharma', role: 'student', email: 'aarav@am.students.amrita.edu', is_student_verified: false, credit_balance_paise: 0, drop_point: 'Hostel Block A' },
      kitchen: { id: 'usr_kitchen_vikram', phone: '9876500002', full_name: 'Chef Vikram Nair', role: 'kitchen', email: 'vikram@annapurnakitchen.in', is_student_verified: false, drop_point: 'Campus Kitchen Hub' },
      delivery: { id: 'usr_delivery_ravi', phone: '9876500003', full_name: 'Ravi Kumar', role: 'delivery', email: 'ravi.fleet@swiggycampus.demo', is_student_verified: false, drop_point: 'Hostel Block A' },
      admin: { id: 'usr_admin_meera', phone: '9876500004', full_name: 'Meera Krishnan', role: 'admin', email: 'campus.ops@swiggy.demo', is_student_verified: false, drop_point: 'Campus Ops Desk' }
    },
    kitchens: [
      { id: 'kit_annapurna', name: 'Annapurna Campus Kitchen', tagline: 'Homestyle Kerala & North Indian tiffins cooked fresh daily', area: 'Clappana Road (near Main Gate)', distance_km: 0.4, is_pure_veg: false, hygiene_rating: 'A+ Verified', avg_rating: 4.6, total_ratings: 184, fssai_number: '11324001000421', bank_account_masked: 'XXXX-XXXX-4821', onboarding_status: 'verified', cuisine_tags: ['South Indian', 'North Indian', 'Light'], hygiene_notes: 'Audited weekly. Stainless steel steam kitchen.', min_meal_paise: 5000, menu: makeSeedMenu('Rajma chawal, salad & curd', 'Homestyle chicken curry & rice'), reviews: [{ user_name: 'Ananya R.', rating: 5, comment: 'Rajma chawal feels just like home!' }] },
      { id: 'kit_dakshin', name: 'Dakshin Tiffin House', tagline: 'Pure-veg light South Indian meals & steamed breakfasts', area: 'Kollam-Karunagappally Bypass', distance_km: 0.7, is_pure_veg: true, hygiene_rating: 'A+ Verified', avg_rating: 4.7, total_ratings: 142, fssai_number: '11324001000812', bank_account_masked: 'XXXX-XXXX-7740', onboarding_status: 'verified', cuisine_tags: ['South Indian', 'Pure Veg', 'Light'], hygiene_notes: 'Pure veg kitchen, zero cross-contamination.', min_meal_paise: 5000, menu: makeSeedMenu('Mini Kerala meals & avial', null), reviews: [{ user_name: 'Divya N.', rating: 5, comment: 'Super light steamed idlis before my 8 AM lab.' }] },
      { id: 'kit_rasoi', name: 'Ghar Ki Rasoi', tagline: 'North Indian comfort dabbas, rotis & dal tadka', area: 'Vallikkavu Junction', distance_km: 1.1, is_pure_veg: false, hygiene_rating: 'A Verified', avg_rating: 4.4, total_ratings: 96, fssai_number: '11324001001109', bank_account_masked: 'XXXX-XXXX-2204', onboarding_status: 'verified', cuisine_tags: ['North Indian', 'Comfort', 'Protein'], hygiene_notes: 'Separate veg/non-veg prep zones.', min_meal_paise: 5000, menu: makeSeedMenu('Dal tadka, jeera rice & 3 rotis', 'Dhaba chicken & 3 rotis'), reviews: [{ user_name: 'Rohan V.', rating: 4, comment: 'Great rotis, never rubbery.' }] },
      { id: 'kit_millet', name: 'GreenBowl Millet Mess', tagline: 'Light, high-protein campus bowls & clean homestyle thalis', area: 'Beach Road Hostel Lane', distance_km: 0.9, is_pure_veg: true, hygiene_rating: 'A+ Verified', avg_rating: 4.8, total_ratings: 78, fssai_number: '11324001001532', bank_account_masked: 'XXXX-XXXX-9013', onboarding_status: 'verified', cuisine_tags: ['Healthy', 'Light', 'Pure Veg'], hygiene_notes: 'Low-oil cooking, compostable boxes.', min_meal_paise: 5000, menu: makeSeedMenu('Foxtail millet pulao & raita', null), reviews: [{ user_name: 'Sneha M.', rating: 5, comment: 'Best healthy option near campus.' }] },
      { id: 'kit_coastal_pending', name: 'Malabar Spice Kitchen (Pending)', tagline: 'Authentic coastal curries awaiting hygiene audit', area: 'Azheekal Bridge Road', distance_km: 1.6, is_pure_veg: false, hygiene_rating: 'Review Pending', avg_rating: 4.5, total_ratings: 0, fssai_number: '11325009004411', bank_account_masked: 'XXXX-XXXX-6655', onboarding_status: 'pending', cuisine_tags: ['Coastal', 'Kerala'], hygiene_notes: 'Pending campus ops inspection.', min_meal_paise: 5000, menu: makeSeedMenu('Veg coastal thali', 'Malabar chicken curry'), reviews: [] }
    ],
    baselineForecast: {
      kit_annapurna: { breakfast: { veg: 24, nonveg: 10, skipped: 2 }, lunch: { veg: 42, nonveg: 18, skipped: 4 }, dinner: { veg: 37, nonveg: 14, skipped: 1 } },
      kit_dakshin: { breakfast: { veg: 16, nonveg: 0, skipped: 1 }, lunch: { veg: 26, nonveg: 0, skipped: 2 }, dinner: { veg: 20, nonveg: 0, skipped: 1 } },
      kit_rasoi: { breakfast: { veg: 10, nonveg: 4, skipped: 1 }, lunch: { veg: 16, nonveg: 9, skipped: 2 }, dinner: { veg: 15, nonveg: 8, skipped: 1 } },
      kit_millet: { breakfast: { veg: 12, nonveg: 0, skipped: 0 }, lunch: { veg: 22, nonveg: 0, skipped: 1 }, dinner: { veg: 18, nonveg: 0, skipped: 0 } }
    },
    subscription: null,
    mealSlots: [],
    creditLedger: [],
    verifications: [{ id: 'ver_demo_priya', user_id: 'usr_student_aarav', student_name: 'Aarav Sharma', method: 'id_card', id_card_filename: 'amrita_student_id_sample.jpg', status: 'pending' }],
    complaints: [
      { id: 'cmp_sample_01', student_name: 'Sample Student 1', category: 'Delay', description: 'Lunch arrived 12 minutes past Block A slot (sample).', status: 'open', refund_paise: 0 },
      { id: 'cmp_sample_02', student_name: 'Sample Student 4', category: 'Portion', description: 'Curd cup was missing (sample).', status: 'open', refund_paise: 0 }
    ],
    serviceReports: [],
    deliveryOrders: [
      { id: 'ord_demo_1', student_name: 'Aarav Sharma', kitchen_name: 'Annapurna Campus Kitchen', meal_type: 'lunch', dish_name: 'Rajma chawal, salad & curd', is_nonveg: false, drop_point: 'Hostel Block A', time_slot: '12:30 - 01:30 PM', delivery_status: 'preparing', handover_code: '4829' },
      { id: 'ord_demo_2', student_name: 'Sample Student 12', kitchen_name: 'Dakshin Tiffin House', meal_type: 'lunch', dish_name: 'Mini Kerala meals & avial', is_nonveg: false, drop_point: 'Hostel Block B', time_slot: '12:30 - 01:30 PM', delivery_status: 'picked_up', handover_code: '7314' }
    ],
    mcpLogs: [
      { id: 'mcp_seed_1', provider: 'MockProvider', is_simulated: true, tool_name: 'get_addresses', request: { page: 1, pageSize: 10 }, response: { success: true }, status: 'ok', created_at: new Date().toISOString() }
    ],
    tomorrowDate: tmr
  };
}

function loadDb() {
  try {
    const raw = localStorage.getItem(DEMO_STORE_KEY);
    if (raw) return JSON.parse(raw);
  } catch {
    // ignore storage errors
  }
  const db = buildSeedDb();
  saveDb(db);
  return db;
}

function saveDb(db) {
  try {
    localStorage.setItem(DEMO_STORE_KEY, JSON.stringify(db));
  } catch {
    // ignore storage errors
  }
}

function computeForecast(db, kitchenId) {
  const kitchen = db.kitchens.find((k) => k.id === kitchenId) || db.kitchens[0];
  const base = db.baselineForecast[kitchenId] || { breakfast: { veg: 8, nonveg: 0, skipped: 0 }, lunch: { veg: 14, nonveg: 0, skipped: 0 }, dinner: { veg: 10, nonveg: 0, skipped: 0 } };
  const tmr = isoOffset(1);
  const byMeal = {};
  let totalCook = 0;
  let totalVeg = 0;
  let totalNv = 0;
  let totalSkip = 0;

  for (const mt of ['breakfast', 'lunch', 'dinner']) {
    let veg = base[mt].veg;
    let nv = base[mt].nonveg;
    let skipped = base[mt].skipped;
    for (const s of db.mealSlots) {
      if (s.kitchen_id === kitchenId && s.meal_date === tmr && s.meal_type === mt) {
        if (s.state === 'skipped') skipped += 1;
        else if (s.state !== 'paused') {
          if (s.is_nonveg) nv += 1;
          else veg += 1;
        }
      }
    }
    const cook = veg + nv;
    byMeal[mt] = { to_cook: cook, veg, nonveg: nv, skipped, suggested_prep: cook > 0 ? Math.floor((cook * 105 + 99) / 100) : 0 };
    totalCook += cook;
    totalVeg += veg;
    totalNv += nv;
    totalSkip += skipped;
  }

  return {
    kitchen_id: kitchenId,
    kitchen_name: kitchen.name,
    meal_date: tmr,
    is_sample_data: true,
    totals: {
      to_cook: totalCook,
      veg: totalVeg,
      nonveg: totalNv,
      skipped: totalSkip,
      paused: 0,
      suggested_prep: totalCook > 0 ? Math.floor((totalCook * 105 + 99) / 100) : 0
    },
    by_meal: byMeal,
    batches: [
      { drop_point: 'Hostel Block A', total: Math.ceil(totalCook * 0.35), veg: Math.ceil(totalVeg * 0.35), nonveg: Math.ceil(totalNv * 0.35), breakfast: Math.ceil(byMeal.breakfast.to_cook * 0.35), lunch: Math.ceil(byMeal.lunch.to_cook * 0.35), dinner: Math.ceil(byMeal.dinner.to_cook * 0.35) },
      { drop_point: 'Hostel Block B', total: Math.floor(totalCook * 0.35), veg: Math.floor(totalVeg * 0.35), nonveg: Math.floor(totalNv * 0.35), breakfast: Math.floor(byMeal.breakfast.to_cook * 0.35), lunch: Math.floor(byMeal.lunch.to_cook * 0.35), dinner: Math.floor(byMeal.dinner.to_cook * 0.35) },
      { drop_point: 'Main Gate', total: Math.max(0, totalCook - Math.ceil(totalCook * 0.35) - Math.floor(totalCook * 0.35)), veg: Math.max(0, totalVeg - Math.ceil(totalVeg * 0.35) - Math.floor(totalVeg * 0.35)), nonveg: Math.max(0, totalNv - Math.ceil(totalNv * 0.35) - Math.floor(totalNv * 0.35)), breakfast: byMeal.breakfast.to_cook - Math.ceil(byMeal.breakfast.to_cook * 0.35) - Math.floor(byMeal.breakfast.to_cook * 0.35), lunch: byMeal.lunch.to_cook - Math.ceil(byMeal.lunch.to_cook * 0.35) - Math.floor(byMeal.lunch.to_cook * 0.35), dinner: byMeal.dinner.to_cook - Math.ceil(byMeal.dinner.to_cook * 0.35) - Math.floor(byMeal.dinner.to_cook * 0.35) }
    ]
  };
}

export async function demoRequest(path, options = {}) {
  const db = loadDb();
  const method = (options.method || 'GET').toUpperCase();
  const body = options.body && !(options.body instanceof FormData) ? JSON.parse(options.body) : {};
  const [pathname, queryStr = ''] = path.split('?');
  const params = new URLSearchParams(queryStr);
  const currentUser = db.users[db.activeRole] || db.users.student;

  if (pathname === '/health') {
    return {
      overall: 'degraded_fallback',
      demo_mode: true,
      mcp_provider: 'mock',
      annual_plan_enabled: false,
      fallback_services: ['PostgreSQL', 'MongoDB', 'Redis', 'Elasticsearch', 'Cassandra', 'Qdrant'],
      databases: [
        { name: 'PostgreSQL', role: 'Source of truth (money, subscriptions, outbox)', status: 'fallback', mode: 'browser_demo', latency_ms: 0.4 },
        { name: 'MongoDB', role: 'kitchen_profiles, weekly_menus, reviews', status: 'fallback', mode: 'browser_demo', latency_ms: 0.2 },
        { name: 'Redis', role: 'OTP, locks, idempotency, live forecast', status: 'fallback', mode: 'browser_demo', latency_ms: 0.1 },
        { name: 'Elasticsearch', role: 'Search, autocomplete, geo-distance', status: 'fallback', mode: 'browser_demo', latency_ms: 0.3 },
        { name: 'Cassandra', role: 'Event history', status: 'fallback', mode: 'browser_demo', latency_ms: 0.2 },
        { name: 'Qdrant', role: 'Semantic dish recs (BAAI/bge-small-en-v1.5)', status: 'fallback', mode: 'browser_demo', latency_ms: 0.3 }
      ]
    };
  }

  if (pathname === '/auth/demo-login') {
    db.activeRole = body.role in db.users ? body.role : 'student';
    saveDb(db);
    return { token: `demo_${db.activeRole}`, user: db.users[db.activeRole] };
  }
  if (pathname === '/auth/me') return { user: currentUser };
  if (pathname === '/auth/otp/send') {
    db.otps[body.phone] = '4829';
    saveDb(db);
    return { dev_otp: '4829', expires_in_seconds: 300 };
  }
  if (pathname === '/auth/otp/verify') {
    db.activeRole = 'student';
    saveDb(db);
    return { token: 'demo_student', user: db.users.student };
  }
  if (pathname === '/auth/student/email/send') {
    db.otps[body.email] = '4829';
    saveDb(db);
    return { dev_otp: '4829', expires_in_seconds: 300 };
  }
  if (pathname === '/auth/student/email/verify') {
    db.users.student.email = body.email;
    db.users.student.is_student_verified = true;
    saveDb(db);
    return { user: db.users.student, message: 'Student verified — 10% discount unlocked!' };
  }
  if (pathname === '/auth/student/id-upload') {
    return { status: 'pending', message: 'ID card metadata queued for admin approval (static demo).' };
  }

  if (pathname === '/student/kitchens') {
    const q = (params.get('q') || '').toLowerCase();
    const vegOnly = params.get('veg_only') === 'true';
    const items = db.kitchens.filter((k) => {
      if (k.onboarding_status !== 'verified') return false;
      if (vegOnly && !k.is_pure_veg) return false;
      if (q && !`${k.name} ${k.tagline} ${(k.cuisine_tags || []).join(' ')}`.toLowerCase().includes(q)) return false;
      return true;
    });
    return { kitchens: items, engine: 'static_demo_fallback', fallback_message: 'Static browser demo active (run backend locally or in Codespaces for live API + 6-DB adapters).', autocomplete: [] };
  }

  if (pathname === '/student/recommendations') {
    const vegOnly = params.get('veg_only') === 'true';
    const out = [];
    for (const k of db.kitchens.filter((x) => x.onboarding_status === 'verified')) {
      const m = k.menu[0]?.breakfast;
      if (m) out.push({ id: `${k.id}-b`, kitchen_id: k.id, kitchen_name: k.name, name: m.veg, day: 'Mon', meal_type: 'breakfast', is_nonveg: false });
      const l = k.menu[0]?.lunch;
      if (l && (!vegOnly || k.is_pure_veg)) out.push({ id: `${k.id}-l`, kitchen_id: k.id, kitchen_name: k.name, name: l.veg, day: 'Mon', meal_type: 'lunch', is_nonveg: false });
    }
    return { items: out.slice(0, 6), engine: 'static_demo_cosine', fallback_message: 'Static browser demo recommendation fallback.' };
  }

  const kitchenDetailMatch = pathname.match(/^\/student\/kitchens\/([^/]+)$/);
  if (kitchenDetailMatch) {
    const k = db.kitchens.find((x) => x.id === kitchenDetailMatch[1] && x.onboarding_status === 'verified');
    if (!k) throw new Error('Verified kitchen not found');
    return {
      kitchen: k,
      profile: { hygiene_notes: k.hygiene_notes, cuisine_tags: k.cuisine_tags },
      weekly_menu: { days: k.menu },
      reviews: k.reviews || [],
      available_durations: Object.values(DURATIONS),
      pricing_label: 'Sample pricing'
    };
  }

  if (pathname === '/student/plan/quote') {
    return calcQuote(body.duration_key, body.meal_types, body.is_nonveg, db.users.student.is_student_verified);
  }

  if (pathname === '/student/checkout') {
    const k = db.kitchens.find((x) => x.id === body.kitchen_id);
    const q = calcQuote(body.duration_key, body.meal_types, body.is_nonveg, db.users.student.is_student_verified);
    const tmr = isoOffset(1);
    const subId = `sub_${Date.now()}`;
    db.subscription = {
      id: subId, kitchen_id: k.id, kitchen_name: k.name, duration_key: q.duration_key, days_total: q.days,
      meal_types: q.meal_types, is_nonveg: q.is_nonveg, is_student_verified: db.users.student.is_student_verified,
      start_date: tmr, end_date: isoOffset(q.days), paused_days: 0, status: 'active', drop_point: body.drop_point,
      total_paid_paise: q.total_paid_paise
    };
    db.mealSlots = [];
    for (let i = 0; i < q.days; i++) {
      const mdate = isoOffset(i + 1);
      const dm = k.menu[i % k.menu.length];
      for (const mt of q.meal_types) {
        const mobj = dm?.[mt] || { veg: 'Homestyle thali' };
        db.mealSlots.push({
          id: `ms_${subId}_${mdate}_${mt[0]}`, meal_date: mdate, meal_type: mt, is_nonveg: q.is_nonveg,
          kitchen_id: k.id, dish_name: q.is_nonveg && mobj.nonveg ? mobj.nonveg : mobj.veg,
          list_price_paise: q.per_meal_list_paise[mt], paid_price_paise: q.per_meal_paid_paise[mt],
          state: 'scheduled', drop_point: body.drop_point, time_slot: SLOTS_TIME[mt],
          delivery_status: 'scheduled', handover_code: '4829', can_modify: true
        });
      }
    }
    saveDb(db);
    notifyForecast(db, k.id);
    return { subscription_id: subId, payment_status: 'simulated_paid' };
  }

  if (pathname === '/student/pass') {
    return { user: db.users.student, subscription: db.subscription, tomorrow_date: isoOffset(1), next_modifiable_date: isoOffset(1), meal_slots: db.mealSlots, credit_ledger: db.creditLedger, complaints: db.complaints };
  }

  const skipMatch = pathname.match(/^\/student\/meals\/([^/]+)\/skip$/);
  if (skipMatch) {
    const slot = db.mealSlots.find((s) => s.id === skipMatch[1]);
    if (!slot) throw new Error('Meal slot not found');
    if (slot.state === 'skipped') return { state: 'skipped', credit_added_paise: 0, idempotent_replay: true, message: 'Already skipped — no duplicate credit added.' };
    slot.state = 'skipped';
    db.users.student.credit_balance_paise += slot.paid_price_paise;
    db.creditLedger.unshift({ id: `led_${Date.now()}`, event_type: 'skip_credit', amount_paise: slot.paid_price_paise, note: `Skipped ${slot.meal_type} on ${slot.meal_date} (paid price credited)`, created_at: new Date().toISOString() });
    saveDb(db);
    notifyForecast(db, slot.kitchen_id);
    return { state: 'skipped', credit_added_paise: slot.paid_price_paise, message: `Skipped! ₹${(slot.paid_price_paise / 100).toFixed(2)} credited.` };
  }

  const confMatch = pathname.match(/^\/student\/meals\/([^/]+)\/confirm$/);
  if (confMatch) {
    const slot = db.mealSlots.find((s) => s.id === confMatch[1]);
    if (!slot) throw new Error('Meal slot not found');
    const wasSkipped = slot.state === 'skipped';
    slot.state = 'confirmed';
    if (wasSkipped) {
      db.users.student.credit_balance_paise = Math.max(0, db.users.student.credit_balance_paise - slot.paid_price_paise);
      db.creditLedger.unshift({ id: `led_${Date.now()}`, event_type: 'skip_reversal', amount_paise: -slot.paid_price_paise, note: `Skip undone for ${slot.meal_type} on ${slot.meal_date}`, created_at: new Date().toISOString() });
    }
    saveDb(db);
    notifyForecast(db, slot.kitchen_id);
    return { state: 'confirmed', message: wasSkipped ? 'Confirmed! Skip credit reversed.' : 'Meal confirmed!' };
  }

  if (pathname.match(/^\/student\/subscriptions\/[^/]+\/pause$/)) {
    if (db.subscription) {
      db.subscription.status = 'paused';
      db.subscription.paused_days += 1;
      db.mealSlots.forEach((s) => { if (s.state === 'scheduled' || s.state === 'confirmed') s.state = 'paused'; s.can_modify = false; });
      saveDb(db);
      notifyForecast(db, db.subscription.kitchen_id);
    }
    return { status: 'paused' };
  }
  if (pathname.match(/^\/student\/subscriptions\/[^/]+\/resume$/)) {
    if (db.subscription) {
      db.subscription.status = 'active';
      db.mealSlots.forEach((s) => { if (s.state === 'paused') s.state = 'scheduled'; s.can_modify = true; });
      saveDb(db);
      notifyForecast(db, db.subscription.kitchen_id);
    }
    return { status: 'active' };
  }

  const rateMatch = pathname.match(/^\/student\/meals\/([^/]+)\/rate$/);
  if (rateMatch) {
    const slot = db.mealSlots.find((s) => s.id === rateMatch[1]);
    if (slot) { slot.rating = body.rating; slot.rating_comment = body.comment; }
    saveDb(db);
    return { rating: body.rating };
  }
  if (pathname === '/student/complaints') {
    db.complaints.unshift({ id: `cmp_${Date.now()}`, student_name: db.users.student.full_name, category: body.category, description: body.description, status: 'open', refund_paise: 0 });
    saveDb(db);
    return { status: 'open' };
  }
  const noteMatch = pathname.match(/^\/student\/meals\/([^/]+)\/note$/);
  if (noteMatch) {
    const slot = db.mealSlots.find((s) => s.id === noteMatch[1]);
    if (slot) slot.note_to_kitchen = (body.note || '').trim().slice(0, 120);
    saveDb(db);
    return { meal_slot_id: noteMatch[1], note_to_kitchen: slot?.note_to_kitchen || '' };
  }

  if (pathname === '/kitchen/mine') return { kitchens: db.kitchens };
  const fcMatch = pathname.match(/^\/kitchen\/([^/]+)\/forecast(\/rebuild)?$/);
  if (fcMatch) {
    const fc = computeForecast(db, fcMatch[1]);
    return fcMatch[2] ? { forecast: fc } : fc;
  }
  const sumMatch = pathname.match(/^\/kitchen\/([^/]+)\/summary$/);
  if (sumMatch) {
    const k = db.kitchens.find((x) => x.id === sumMatch[1]) || db.kitchens[0];
    return { kitchen_id: k.id, estimated_partner_payout_paise: 326400, avg_rating: k.avg_rating, total_ratings: k.total_ratings, reviews: k.reviews || [] };
  }
  const menuMatch = pathname.match(/^\/kitchen\/([^/]+)\/menu$/);
  if (menuMatch) {
    const k = db.kitchens.find((x) => x.id === menuMatch[1]) || db.kitchens[0];
    if (method === 'PUT') { k.menu = body.days; saveDb(db); return { updated: true }; }
    return { days: k.menu };
  }
  if (pathname.match(/^\/kitchen\/[^/]+\/service-report$/)) {
    const waste = body.prepared_count > 0 ? Math.round((body.leftover_count / body.prepared_count) * 1000) / 10 : 0;
    db.serviceReports.push({ ...body, waste_per_100: waste });
    saveDb(db);
    return { waste_per_100: waste };
  }
  if (pathname === '/kitchen/onboard') {
    const nk = { id: `kit_${Date.now()}`, name: body.name, area: body.area, fssai_number: body.fssai_number, bank_account_masked: `XXXX-XXXX-${(body.bank_account_last4 || '4321').slice(-4)}`, onboarding_status: 'under_review', is_pure_veg: false, hygiene_rating: 'Review Pending', avg_rating: 0, total_ratings: 0, cuisine_tags: ['Homestyle'], menu: makeSeedMenu('Homestyle veg meal', 'Homestyle chicken meal'), reviews: [] };
    db.kitchens.push(nk);
    saveDb(db);
    return { kitchen_id: nk.id, onboarding_status: nk.onboarding_status };
  }

  if (pathname === '/delivery/batches') {
    return {
      meal_date: isoOffset(1),
      batches: db.deliveryOrders.map((o) => ({
        drop_point: o.drop_point,
        time_slot: o.time_slot,
        total_orders: 1,
        orders: [{ ...o, handover_hint: `••${o.handover_code.slice(-2)}` }]
      }))
    };
  }
  const delStatus = pathname.match(/^\/delivery\/orders\/([^/]+)\/status$/);
  if (delStatus) {
    const o = db.deliveryOrders.find((x) => x.id === delStatus[1]);
    if (o) o.delivery_status = body.status;
    saveDb(db);
    return { delivery_status: body.status };
  }
  const delHand = pathname.match(/^\/delivery\/orders\/([^/]+)\/handover$/);
  if (delHand) {
    const o = db.deliveryOrders.find((x) => x.id === delHand[1]);
    if (!o || body.code !== o.handover_code) throw new Error('Handover code mismatch. Try 4829 for the sample Block A drop.');
    o.delivery_status = 'delivered';
    saveDb(db);
    return { verified: true };
  }

  if (pathname === '/admin/queues') return { kitchens: db.kitchens, student_verifications: db.verifications, complaints: db.complaints };
  if (pathname === '/admin/system-status') return demoRequest('/health');
  if (pathname === '/admin/integrations') {
    return {
      integrations: [
        { key: 'SWIGGY_MCP_BEARER_TOKEN', service: 'Swiggy Food MCP (OAuth 2.1)', configured: false, mode: 'simulated', purpose: 'Locked-meal ordering via mcp.swiggy.com/food' },
        { key: 'RAZORPAY_KEY_ID', service: 'Razorpay Test Payments', configured: false, mode: 'simulated', purpose: 'UPI / wallet sandbox checkout' },
        { key: 'MSG91_AUTH_KEY / TWILIO_ACCOUNT_SID', service: 'SMS OTP Delivery', configured: false, mode: 'dev_otp', purpose: 'Phone login OTP verification' },
        { key: 'RESEND_API_KEY', service: 'College Email OTP', configured: false, mode: 'dev_otp', purpose: 'Instant .edu / .ac.in verification emails' },
        { key: 'GOOGLE_MAPS_API_KEY', service: 'Google Maps & Geocoding', configured: false, mode: 'haversine_fallback', purpose: 'Off-campus PG drop pin & ETA routing' },
        { key: 'CLOUDINARY_CLOUD_NAME', service: 'Cloudinary Media Storage', configured: false, mode: 'local_assets', purpose: 'Kitchen hygiene photos & ID cards' },
        { key: 'GEMINI_API_KEY / OPENAI_API_KEY', service: 'AI Meal Assistant (Optional)', configured: false, mode: 'local_fastembed', purpose: 'Natural-language nutrition summaries' }
      ]
    };
  }
  if (pathname === '/admin/metrics') {
    return {
      is_sample_data: true,
      kpis: { plan_renewal_rate_pct: 64.0, skip_rate_pct: 7.4, on_time_delivery_pct: 94.2, meals_wasted_per_100: 1.6, avg_rating: 4.6, outbox_processed: 148 },
      by_kitchen: db.kitchens.filter((k) => k.onboarding_status === 'verified').map((k) => {
        const fc = computeForecast(db, k.id);
        return { kitchen: k.name.split(' ')[0], orders: fc.totals.to_cook, skipped: fc.totals.skipped };
      })
    };
  }
  const revKit = pathname.match(/^\/admin\/kitchens\/([^/]+)\/review$/);
  if (revKit) {
    const k = db.kitchens.find((x) => x.id === revKit[1]);
    if (k) { k.onboarding_status = body.decision; k.hygiene_rating = 'A Verified'; }
    saveDb(db);
    return { status: body.decision };
  }
  const revVer = pathname.match(/^\/admin\/verifications\/([^/]+)\/review$/);
  if (revVer) {
    const v = db.verifications.find((x) => x.id === revVer[1]);
    if (v) { v.status = body.decision; if (body.decision === 'verified') db.users.student.is_student_verified = true; }
    saveDb(db);
    return { status: body.decision };
  }
  const resCmp = pathname.match(/^\/admin\/complaints\/([^/]+)\/resolve$/);
  if (resCmp) {
    const c = db.complaints.find((x) => x.id === resCmp[1]);
    if (c) {
      c.status = body.refund_paise > 0 ? 'refunded' : 'resolved';
      c.refund_paise = body.refund_paise;
      db.users.student.credit_balance_paise += body.refund_paise;
    }
    saveDb(db);
    return { status: c?.status || 'resolved' };
  }

  if (pathname === '/mcp/activity') {
    return { active_provider: 'mock', swiggy_mcp_endpoint: 'https://mcp.swiggy.com/food', real_orders_enabled: false, logs: db.mcpLogs };
  }
  if (pathname === '/mcp/run-flow') {
    const tools = ['get_addresses', 'search_menu', 'update_food_cart', 'get_food_cart', 'apply_food_coupon', 'get_payment_options', 'place_food_order', 'track_food_order'];
    const runList = body.user_confirmed ? tools : tools.slice(0, 7);
    const steps = runList.map((tool) => ({
      tool_name: tool,
      request: { simulated: true, drop_point: db.users.student.drop_point },
      response: { success: body.user_confirmed || tool !== 'place_food_order' },
      status: !body.user_confirmed && tool === 'place_food_order' ? 'awaiting_confirmation' : 'ok',
      is_simulated: true
    }));
    steps.slice().reverse().forEach((s) => db.mcpLogs.unshift({ id: `mcp_${Date.now()}_${Math.random().toString(36).slice(2, 6)}`, provider: 'MockProvider', created_at: new Date().toISOString(), ...s }));
    db.mcpLogs = db.mcpLogs.slice(0, 30);
    saveDb(db);
    return { provider: 'MockProvider', is_simulated: true, steps };
  }

  if (pathname === '/admin/reset-demo') {
    const fresh = buildSeedDb();
    saveDb(fresh);
    return { reset: true };
  }

  throw new Error(`Demo endpoint not implemented: ${method} ${pathname}`);
}
