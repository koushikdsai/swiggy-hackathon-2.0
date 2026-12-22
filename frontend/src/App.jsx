import { useEffect, useState } from 'react';
import { Bike, ChefHat, GraduationCap, LogOut, RotateCcw, Shield } from 'lucide-react';
import Badge from './components/Badge';
import Button from './components/Button';
import FallbackBanner from './components/FallbackBanner';
import NavTabs from './components/NavTabs';
import { apiRequest, getStoredToken, setStoredToken } from './lib/api';
import AdminDashboard from './pages/AdminDashboard';
import AuthGate from './pages/AuthGate';
import DeliveryDashboard from './pages/DeliveryDashboard';
import KitchenDashboard from './pages/KitchenDashboard';
import KitchenDetail from './pages/KitchenDetail';
import MyMealPass from './pages/MyMealPass';
import StudentHome from './pages/StudentHome';

export default function App() {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);
  const [studentTab, setStudentTab] = useState('home');
  const [selectedKitchenId, setSelectedKitchenId] = useState(null);
  const [health, setHealth] = useState({ fallback_services: [], mcp_provider: 'mock' });
  const [toast, setToast] = useState('');

  const loadHealth = () => {
    apiRequest('/health').then(setHealth).catch(() => {});
  };

  useEffect(() => {
    loadHealth();
    const token = getStoredToken();
    if (!token) {
      setLoading(false);
      return;
    }
    apiRequest('/auth/me')
      .then((res) => setUser(res.user))
      .catch(() => setStoredToken(''))
      .finally(() => setLoading(false));
  }, []);

  const flash = (msg) => {
    setToast(msg);
    setTimeout(() => setToast(''), 3500);
  };

  const switchRole = async (role) => {
    try {
      const res = await apiRequest('/auth/demo-login', {
        method: 'POST',
        body: JSON.stringify({ role })
      });
      setStoredToken(res.token);
      setUser(res.user);
      setSelectedKitchenId(null);
      if (role === 'student') setStudentTab('home');
      flash(`Switched to ${res.user.full_name} (${role})`);
    } catch (e) {
      flash(e.message);
    }
  };

  const handleResetDemo = async () => {
    try {
      await apiRequest('/admin/reset-demo', { method: 'POST' });
      const res = await apiRequest('/auth/demo-login', {
        method: 'POST',
        body: JSON.stringify({ role: user?.role || 'student' })
      });
      setStoredToken(res.token);
      setUser(res.user);
      setSelectedKitchenId(null);
      setStudentTab('home');
      loadHealth();
      flash('Demo reset to fresh seeded state (~140 subscribers).');
    } catch (e) {
      flash(e.message);
    }
  };

  const logout = () => {
    setStoredToken('');
    setUser(null);
  };

  return (
    <div className="flex min-h-screen flex-col">
      <header className="sticky top-0 z-40 border-b border-stone-200 bg-white/95 backdrop-blur">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-2 px-4 py-2.5">
          <div className="flex items-center gap-2">
            <div className="grid h-8 w-8 place-items-center rounded-xl bg-brand font-extrabold text-stone-950">
              C
            </div>
            <div className="leading-tight">
              <div className="flex items-center gap-1.5">
                <span className="text-sm font-extrabold text-slate-900">Campus Meal Pass</span>
                <Badge tone="orange" className="text-[10px]">Concept</Badge>
              </div>
              <span className="text-[11px] text-slate-500">Swiggy Food for Thought 2.0</span>
            </div>
          </div>

          {user && (
            <div className="flex flex-wrap items-center gap-2">
              <NavTabs
                active={user.role}
                onChange={switchRole}
                items={[
                  { id: 'student', label: 'Student' },
                  { id: 'kitchen', label: 'Kitchen' },
                  { id: 'delivery', label: 'Delivery' },
                  { id: 'admin', label: 'Admin' }
                ]}
              />
              <Button variant="secondary" onClick={handleResetDemo} className="px-2.5 py-1.5 text-xs">
                <RotateCcw className="h-3.5 w-3.5" /> Reset
              </Button>
              <Button variant="ghost" onClick={logout} className="px-2 py-1.5 text-xs" aria-label="Logout">
                <LogOut className="h-3.5 w-3.5" />
              </Button>
            </div>
          )}
        </div>
      </header>

      <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-4">
        <FallbackBanner fallbackServices={health.fallback_services} />
        {toast && (
          <div className="mb-3 rounded-xl bg-slate-900 px-3 py-2 text-xs font-semibold text-white">
            {toast}
          </div>
        )}

        {loading ? (
          <p className="py-12 text-center text-sm text-slate-500">Starting Campus Meal Pass...</p>
        ) : !user ? (
          <AuthGate onAuthenticated={setUser} />
        ) : user.role === 'student' ? (
          <div className="space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <NavTabs
                active={studentTab}
                onChange={(t) => {
                  setStudentTab(t);
                  setSelectedKitchenId(null);
                }}
                items={[
                  { id: 'home', label: 'Discover Kitchens' },
                  { id: 'pass', label: 'My Meal Pass' }
                ]}
              />
              <span className="text-xs font-semibold text-slate-600">{user.full_name}</span>
            </div>

            {selectedKitchenId ? (
              <KitchenDetail
                kitchenId={selectedKitchenId}
                user={user}
                onBack={() => setSelectedKitchenId(null)}
                onSubscribed={() => {
                  setSelectedKitchenId(null);
                  setStudentTab('pass');
                  flash('Meal Pass activated (simulated payment)!');
                }}
              />
            ) : studentTab === 'home' ? (
              <StudentHome
                user={user}
                onUserUpdate={setUser}
                onSelectKitchen={setSelectedKitchenId}
              />
            ) : (
              <MyMealPass onBrowseKitchens={() => setStudentTab('home')} />
            )}
          </div>
        ) : user.role === 'kitchen' ? (
          <KitchenDashboard />
        ) : user.role === 'delivery' ? (
          <DeliveryDashboard />
        ) : (
          <AdminDashboard onResetDemo={handleResetDemo} />
        )}
      </main>

      <footer className="border-t border-stone-200 bg-white py-3 pb-20 text-center text-[11px] text-slate-500 md:pb-3">
        Concept prototype for Swiggy Food for Thought 2.0 — <strong>not an official Swiggy product</strong>. All prices, menus, payments, bank fields, and kitchen counts are sample demo data.
      </footer>

      {/* Mobile Bottom Navigation Bar */}
      {user && (
        <nav className="fixed bottom-0 left-0 right-0 z-40 grid grid-cols-4 border-t border-stone-200 bg-white/95 py-1.5 backdrop-blur md:hidden" aria-label="Role switcher">
          {[
            { id: 'student', label: 'Student', icon: GraduationCap },
            { id: 'kitchen', label: 'Kitchen', icon: ChefHat },
            { id: 'delivery', label: 'Delivery', icon: Bike },
            { id: 'admin', label: 'Admin', icon: Shield }
          ].map(({ id, label, icon: Icon }) => (
            <button
              key={id}
              type="button"
              onClick={() => switchRole(id)}
              className={`flex flex-col items-center gap-0.5 py-1 text-[10px] font-bold ${
                user.role === id ? 'text-brand-dark' : 'text-slate-500'
              }`}
            >
              <Icon className="h-4 w-4" />
              {label}
            </button>
          ))}
        </nav>
      )}
    </div>
  );
}
