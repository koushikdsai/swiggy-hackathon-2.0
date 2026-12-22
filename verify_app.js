const fs = require('fs');
const vm = require('vm');
const assert = require('assert');

const html = fs.readFileSync(require('path').join(__dirname, 'index.html'), 'utf8');

// 1. Check duplicate IDs
const idMatches = [...html.matchAll(/\bid=['"]([^'"]+)['"]/g)].map(m => m[1]);
const idCounts = {};
for (const id of idMatches) idCounts[id] = (idCounts[id] || 0) + 1;
const dupes = Object.entries(idCounts).filter(([, c]) => c > 1);
assert.strictEqual(dupes.length, 0, 'Duplicate IDs found: ' + JSON.stringify(dupes));

// 2. Check all getElementById targets exist
const scriptMatch = html.match(/<script>([\s\S]*?)<\/script>/);
assert(scriptMatch, 'Missing <script> block');
const scriptCode = scriptMatch[1];

const staticGetIds = [...scriptCode.matchAll(/getElementById\(['"]([^'"$]+)['"]\)/g)].map(m => m[1]);
for (const id of staticGetIds) {
  assert(idCounts[id], 'Missing DOM element for getElementById: ' + id);
}

// 3. Check all onclick handlers exist
const onclickFns = [...html.matchAll(/onclick=['"]([a-zA-Z0-9_]+)\(/g)].map(m => m[1]);
for (const fn of onclickFns) {
  assert(new RegExp('function\\s+' + fn + '\\b').test(scriptCode), 'Missing onclick function: ' + fn);
}

// 4. Lightweight DOM mock + vm execution
function makeClassList() {
  const set = new Set();
  return {
    add: (...c) => c.forEach(x => set.add(x)),
    remove: (...c) => c.forEach(x => set.delete(x)),
    toggle: (c, force) => {
      if (force === undefined) {
        set.has(c) ? set.delete(c) : set.add(c);
      } else {
        force ? set.add(c) : set.delete(c);
      }
    },
    contains: c => set.has(c),
    toString: () => [...set].join(' ')
  };
}

const elements = {};
function makeEl(id, attrs = {}) {
  const cl = makeClassList();
  if (attrs.class) attrs.class.split(/\s+/).filter(Boolean).forEach(c => cl.add(c));
  return {
    id,
    value: attrs.value || '',
    textContent: '',
    innerHTML: '',
    disabled: false,
    style: {},
    attrs: { ...attrs },
    classList: cl,
    offsetWidth: 100,
    focus: () => {},
    addEventListener: () => {},
    getAttribute: k => attrs[k] ?? null,
    setAttribute: (k, v) => { attrs[k] = String(v); }
  };
}

for (const m of html.matchAll(/<([a-z0-9]+)([^>]*)>/gi)) {
  const attrStr = m[2];
  const idM = attrStr.match(/\bid=['"]([^'"]+)['"]/);
  if (idM) {
    const attrs = {};
    for (const a of attrStr.matchAll(/([a-zA-Z0-9_-]+)=['"]([^'"]*)['"]/g)) attrs[a[1]] = a[2];
    elements[idM[1]] = makeEl(idM[1], attrs);
  }
}

function extractAttrNodes(attrName) {
  const list = [];
  for (const m of html.matchAll(new RegExp('<button[^>]*' + attrName + '="([^"]+)"[^>]*>', 'gi'))) {
    list.push(makeEl(attrName + ':' + m[1], { [attrName]: m[1] }));
  }
  return list;
}

const attrSelectorMap = {
  '[data-duration]': extractAttrNodes('data-duration'),
  '[data-diet]': extractAttrNodes('data-diet'),
  '[data-hostel]': extractAttrNodes('data-hostel'),
  '.star-btn': extractAttrNodes('data-star'),
  '.otp-box': [0, 1, 2, 3].map(i => elements['otp-' + i])
};

const docEl = makeEl('html', { 'data-theme': 'light' });
const ctx = vm.createContext({
  document: {
    documentElement: docEl,
    getElementById: id => elements[id] || (elements[id] = makeEl(id)),
    querySelectorAll: sel => attrSelectorMap[sel] || []
  },
  setTimeout: () => 1,
  clearTimeout: () => {},
  console
});
vm.runInContext(scriptCode, ctx);

// Test 1: Theme toggle
assert.strictEqual(docEl.getAttribute('data-theme'), 'light');
ctx.toggleTheme();
assert.strictEqual(docEl.getAttribute('data-theme'), 'dark');
ctx.toggleTheme();
assert.strictEqual(docEl.getAttribute('data-theme'), 'light');

// Test 2: Verification flow + Skip for now + Email check
ctx.submitPhone();
ctx.submitOtp();
ctx.skipStudentVerify();
assert.strictEqual(ctx.calculatePlanPricing().studentDiscount, 0);

ctx.goToStep('student_verify');
elements['input-college-email'].value = 'bad@gmail.com';
ctx.submitStudentEmail();
assert(elements['err-email'].classList.contains('show'), 'Should reject non-college email');
elements['input-college-email'].value = 'aarav@college.edu';
ctx.submitStudentEmail();
assert.strictEqual(ctx.calculatePlanPricing().finalTotal, 2052);

// Test 3: Plan builder pricing variants
ctx.setDuration('7d'); // 7 * 160 = 1120 -> 10% student off = 1008
assert.strictEqual(ctx.calculatePlanPricing().finalTotal, 1008);
ctx.setDuration('30d'); // 30 * 160 = 4800 -> 10% dur = 4320 -> 10% stu = 3888
assert.strictEqual(ctx.calculatePlanPricing().finalTotal, 3888);
ctx.setDiet('nonveg'); // 30 * (160 + 40) = 6000 -> 5400 -> 4860
assert.strictEqual(ctx.calculatePlanPricing().finalTotal, 4860);
ctx.toggleMeal('breakfast'); // 30 * (50+80+80 + 60) = 8100 -> 7290 -> 6561
assert.strictEqual(ctx.calculatePlanPricing().finalTotal, 6561);
ctx.toggleMeal('breakfast');
ctx.setDuration('15d');
ctx.setHostel('Hostel Block A');
ctx.subscribePlan();

// Test 4: Baseline Kitchen View before skip
let k = ctx.computeKitchenMetrics();
assert.strictEqual(k.confirmed, 142);
assert.strictEqual(k.veg, 96);
assert.strictEqual(k.nonVeg, 46);
assert.strictEqual(k.skipped, 12);
assert.strictEqual(k.suggestedPrep, 150);
assert.strictEqual(k.batches['Hostel Block A'], 48);

// Test 5: Skip Tomorrow's Lunch (Non-veg => +₹100 credit, NonVeg 46 -> 45)
ctx.skipTomorrowLunch();
assert.strictEqual(elements['pass-credit-balance'].textContent, '₹100');
assert.strictEqual(elements['lunch-status-badge'].textContent, 'Skipped');
assert.strictEqual(elements['btn-skip-lunch'].textContent, 'Skipped');
k = ctx.computeKitchenMetrics();
assert.strictEqual(k.confirmed, 141);
assert.strictEqual(k.veg, 96);
assert.strictEqual(k.nonVeg, 45);
assert.strictEqual(k.skipped, 13);
assert.strictEqual(k.suggestedPrep, 149);
assert.strictEqual(k.batches['Hostel Block A'], 47);

// Double skip shouldn't double credit
ctx.skipTomorrowLunch();
assert.strictEqual(elements['pass-credit-balance'].textContent, '₹100');

// Test 6: Confirm after skip => removes ₹100 credit, kitchen restores 142/96/46/12/150/48
ctx.confirmTomorrowLunch();
assert.strictEqual(elements['pass-credit-balance'].textContent, '₹0');
assert.strictEqual(elements['lunch-status-badge'].textContent, 'Confirmed');
assert.strictEqual(elements['btn-confirm-lunch'].textContent, 'Confirmed');
k = ctx.computeKitchenMetrics();
assert.strictEqual(k.confirmed, 142);
assert.strictEqual(k.veg, 96);
assert.strictEqual(k.nonVeg, 46);
assert.strictEqual(k.skipped, 12);
assert.strictEqual(k.suggestedPrep, 150);
assert.strictEqual(k.batches['Hostel Block A'], 48);

// Test 7: Veg skip on Hostel Block B => +₹80 credit, Veg 96 -> 95, Hostel Block B 52 -> 51
ctx.goToStep('builder');
ctx.setDiet('veg');
ctx.setHostel('Hostel Block B');
ctx.subscribePlan();
ctx.skipTomorrowLunch();
assert.strictEqual(elements['pass-credit-balance'].textContent, '₹80');
k = ctx.computeKitchenMetrics();
assert.strictEqual(k.confirmed, 141);
assert.strictEqual(k.veg, 95);
assert.strictEqual(k.nonVeg, 46);
assert.strictEqual(k.skipped, 13);
assert.strictEqual(k.suggestedPrep, 149);
assert.strictEqual(k.batches['Hostel Block B'], 51);

// Test 8: Pause / Resume & 5-star rating & Reset
ctx.togglePausePlan();
assert.strictEqual(elements['pass-status-badge'].textContent, 'Paused');
assert.strictEqual(elements['btn-pause-resume'].textContent, 'Resume plan');
assert.strictEqual(elements['lunch-paused-note'].style.display, 'block');
assert(elements['kitchen-sync-text'].textContent.includes('paused'));
ctx.togglePausePlan();
assert.strictEqual(elements['pass-status-badge'].textContent, 'Active');
assert.strictEqual(elements['lunch-paused-note'].style.display, 'none');
ctx.setRating(5);
assert(elements['rating-feedback'].textContent.includes('5/5'));
assert.strictEqual(elements['k-latest-rating'].textContent, 'Latest rating: 5/5 ★');

// Test 9: Buffer rounding regression (no trailing-zero stripping)
assert.strictEqual(ctx.formatBufferValue(140), '147');
assert.strictEqual(ctx.formatBufferValue(141), '148.05');
assert.strictEqual(ctx.formatBufferValue(142), '149.1');
assert.strictEqual(ctx.formatBufferValue(200), '210');

// Test 10: Per-hostel Veg/Non-veg sums match totals + Main gate skip
k = ctx.computeKitchenMetrics();
const sumBatchTotals = Object.values(k.batches).reduce((a, b) => a + b, 0);
const sumBatchVeg = Object.values(k.batchDiet).reduce((a, b) => a + b.veg, 0);
const sumBatchNonVeg = Object.values(k.batchDiet).reduce((a, b) => a + b.nonVeg, 0);
assert.strictEqual(sumBatchTotals, k.confirmed);
assert.strictEqual(sumBatchVeg, k.veg);
assert.strictEqual(sumBatchNonVeg, k.nonVeg);
assert.strictEqual(k.batchDiet['Hostel Block B'].veg, 34); // Veg skipped at Hostel Block B

// Update plan while holding pending ₹80 skip credit => settled cleanly without dangling balance
ctx.goToStep('builder');
ctx.setHostel('Main gate');
ctx.setDiet('nonveg');
ctx.subscribePlan();
assert.strictEqual(elements['pass-credit-balance'].textContent, '₹0');
ctx.skipTomorrowLunch();
assert.strictEqual(elements['pass-credit-balance'].textContent, '₹100');
k = ctx.computeKitchenMetrics();
assert.strictEqual(k.batches['Main gate'], 41);
assert.strictEqual(k.batchDiet['Main gate'].nonVeg, 12);
assert.strictEqual(k.batchDiet['Main gate'].veg, 29);

// Test 11: Pass ID, QR toggle, weekly menu, credit ledger & CSV export
assert.match(elements['pass-id-value'].textContent, /^CMP-2026-\d{4}$/);
assert(elements['pass-qr-svg'].innerHTML.includes('<svg'));
ctx.toggleQrPass();
assert(elements['pass-qr-drawer'].classList.contains('open'));
assert.strictEqual(elements['btn-toggle-qr'].textContent, 'Hide QR pass');
ctx.toggleCreditLedger();
assert(elements['ledger-accordion'].classList.contains('open'));
assert(elements['credit-ledger-list'].innerHTML.includes('skipped'));
assert(elements['pass-weekly-menu-list'].innerHTML.includes('chicken'));
const csv = ctx.buildKitchenCsv();
assert(csv.includes('"Hostel Block A","48","32","16"'));
assert(csv.includes('"Main gate","41","29","12"'));
assert(csv.includes('"Lunches Confirmed","141","96","45"'));

// Test 12: Phone validation rejects invalid Indian numbers
ctx.resetDemo();
k = ctx.computeKitchenMetrics();
assert.strictEqual(k.confirmed, 142);
assert.strictEqual(k.skipped, 12);
assert.strictEqual(k.batchDiet['Hostel Block A'].veg, 32);
assert.strictEqual(k.batchDiet['Hostel Block A'].nonVeg, 16);
assert.strictEqual(elements['k-latest-rating'].style.display, 'none');
assert.strictEqual(elements['kitchen-tab-badge'].style.display, 'none');
assert.strictEqual(elements['k-activity-count'].textContent, '0 events');

elements['input-phone'].value = '1234567890';
ctx.submitPhone();
assert(elements['err-phone'].classList.contains('show'), 'Should reject phone not starting with 6-9');
elements['input-phone'].value = '98765';
ctx.submitPhone();
assert(elements['err-phone'].classList.contains('show'), 'Should reject short phone number');
elements['input-phone'].value = '9123456789';
ctx.submitPhone();
assert(!elements['err-phone'].classList.contains('show'), 'Should accept valid Indian phone');

// Test 13: XSS escaping check for user-derived email/name
ctx.goToStep('student_verify');
assert.strictEqual(ctx.escapeHtml('<script>"x"</script>'), '&lt;script&gt;&quot;x&quot;&lt;/script&gt;');

// Test 14: localStorage persistence & reload into fresh VM context
const storageMap = {};
const mockStorage = {
  getItem: key => (Object.prototype.hasOwnProperty.call(storageMap, key) ? storageMap[key] : null),
  setItem: (key, val) => { storageMap[key] = String(val); },
  removeItem: key => { delete storageMap[key]; }
};
const persistedCtx = vm.createContext({
  document: {
    documentElement: makeEl('html', { 'data-theme': 'light' }),
    getElementById: id => elements[id] || (elements[id] = makeEl(id)),
    querySelectorAll: sel => attrSelectorMap[sel] || []
  },
  localStorage: mockStorage,
  setTimeout: () => 1,
  clearTimeout: () => {},
  console
});
vm.runInContext(scriptCode, persistedCtx);
persistedCtx.toggleTheme();
persistedCtx.submitPhone();
persistedCtx.submitOtp();
persistedCtx.submitStudentEmail();
persistedCtx.setHostel('Hostel Block B');
persistedCtx.subscribePlan();
persistedCtx.skipTomorrowLunch();
assert(storageMap['campus_meal_pass_v1'], 'State should persist in localStorage');

const reloadedCtx = vm.createContext({
  document: {
    documentElement: makeEl('html', { 'data-theme': 'light' }),
    getElementById: id => elements[id] || (elements[id] = makeEl(id)),
    querySelectorAll: sel => attrSelectorMap[sel] || []
  },
  localStorage: mockStorage,
  setTimeout: () => 1,
  clearTimeout: () => {},
  console
});
vm.runInContext(scriptCode, reloadedCtx);
const restoredMetrics = reloadedCtx.computeKitchenMetrics();
assert.strictEqual(restoredMetrics.confirmed, 141);
assert.strictEqual(restoredMetrics.batches['Hostel Block B'], 51);
assert.strictEqual(reloadedCtx.document.documentElement.getAttribute('data-theme'), 'dark');
reloadedCtx.resetDemo();
assert.strictEqual(mockStorage.getItem('campus_meal_pass_v1').includes('"tomorrowLunchStatus":"not_confirmed"'), true);

console.log('ALL_ASSERTIONS_PASSED', JSON.stringify({
  uniqueIds: idMatches.length,
  staticGetIdsChecked: staticGetIds.length,
  onclickHandlersVerified: onclickFns.length,
  testsRun: 14
}));
