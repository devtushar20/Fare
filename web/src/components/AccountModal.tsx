import { useState } from 'react';
import { Crown, Download, LogOut, ShieldCheck, Trash2, X } from 'lucide-react';
import type { UserProfile } from '../types/fare';

interface AccountModalProps {
  open: boolean;
  user: UserProfile | null;
  guestConsents: Record<string, boolean>;
  onClose: () => void;
  onLogin: (email: string, password: string) => Promise<void>;
  onRegister: (email: string, fullName: string, password: string, consents: Record<string, boolean>) => Promise<void>;
  onLogout: () => void;
  onUpdateConsents: (consents: Record<string, boolean>) => Promise<void>;
  onUpgradePremium: () => Promise<void>;
  onExportData: () => Promise<void>;
  onDeleteAccount: () => Promise<void>;
}

export function AccountModal({
  open,
  user,
  guestConsents,
  onClose,
  onLogin,
  onRegister,
  onLogout,
  onUpdateConsents,
  onUpgradePremium,
  onExportData,
  onDeleteAccount,
}: AccountModalProps) {
  const [mode, setMode] = useState<'login' | 'register'>('login');
  const [email, setEmail] = useState('');
  const [fullName, setFullName] = useState('');
  const [password, setPassword] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [consents, setConsents] = useState<Record<string, boolean>>(
    user?.consents || guestConsents,
  );

  if (!open) return null;

  const activeConsents = user ? user.consents : consents;

  const toggleConsent = async (key: string) => {
    const next = { ...activeConsents, [key]: !activeConsents[key] };
    setConsents(next);
    await onUpdateConsents(next);
  };

  const submitAuth = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setBusy(true);
    try {
      if (mode === 'login') {
        await onLogin(email, password);
      } else {
        await onRegister(email, fullName, password, consents);
      }
      setPassword('');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Authentication failed');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 bg-slate-950/55 backdrop-blur-sm flex items-end sm:items-center justify-center p-3 sm:p-4">
      <div className="bg-white w-full max-w-md rounded-[28px] shadow-card p-5 border border-line max-h-[88vh] overflow-y-auto">
        <div className="flex items-center justify-between mb-4">
          <div>
            <h3 className="font-extrabold text-base text-ink">
              {user ? user.full_name : 'Account & Privacy'}
            </h3>
            <p className="text-xs text-muted">
              {user ? `${user.email} · ${user.tier.toUpperCase()} Plan` : 'Sign in or manage DPDP Act privacy preferences'}
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="w-8 h-8 rounded-full bg-subtle hover:bg-gray-200 flex items-center justify-center text-muted"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {!user ? (
          <form onSubmit={submitAuth} className="space-y-2.5 mb-5">
            <div className="flex gap-1.5 bg-subtle p-1 rounded-2xl">
              <button
                type="button"
                onClick={() => setMode('login')}
                className={`flex-1 py-1.5 rounded-xl text-xs font-bold transition ${
                  mode === 'login' ? 'bg-white text-ink shadow-sm' : 'text-muted'
                }`}
              >
                Sign In
              </button>
              <button
                type="button"
                onClick={() => setMode('register')}
                className={`flex-1 py-1.5 rounded-xl text-xs font-bold transition ${
                  mode === 'register' ? 'bg-white text-ink shadow-sm' : 'text-muted'
                }`}
              >
                Create Account
              </button>
            </div>

            {mode === 'register' && (
              <input
                type="text"
                required
                placeholder="Full Name"
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                className="w-full px-3.5 py-2.5 rounded-xl bg-subtle border border-line text-xs font-medium outline-none focus:border-brand"
              />
            )}
            <input
              type="email"
              required
              placeholder="Email address"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="w-full px-3.5 py-2.5 rounded-xl bg-subtle border border-line text-xs font-medium outline-none focus:border-brand"
            />
            <input
              type="password"
              required
              minLength={8}
              placeholder="Password (min 8 chars)"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="w-full px-3.5 py-2.5 rounded-xl bg-subtle border border-line text-xs font-medium outline-none focus:border-brand"
            />
            {error && <p className="text-xs text-red-600 font-medium">{error}</p>}
            <button
              type="submit"
              disabled={busy}
              className="w-full py-2.5 rounded-xl bg-brand hover:bg-brand-dark text-white text-xs font-bold transition press"
            >
              {busy ? 'Please wait…' : mode === 'login' ? 'Sign In' : 'Create FARE Account'}
            </button>
          </form>
        ) : (
          <div className="space-y-2.5 mb-5">
            {user.tier !== 'premium' ? (
              <div className="p-3.5 rounded-2xl bg-brand-soft/45 border border-brand/30 flex items-center justify-between gap-2">
                <div className="min-w-0">
                  <div className="flex items-center gap-1.5 text-xs font-extrabold text-brand-dark">
                    <Crown className="w-3.5 h-3.5" />
                    <span>FARE Premium</span>
                  </div>
                  <p className="text-[11px] text-ink mt-0.5">
                    Ad-free experience, unlimited fare alerts & extended price trends.
                  </p>
                </div>
                <button
                  type="button"
                  onClick={onUpgradePremium}
                  className="px-3 py-1.5 rounded-xl bg-brand text-white text-[11px] font-bold shrink-0 press"
                >
                  Activate
                </button>
              </div>
            ) : (
              <div className="p-3 rounded-2xl bg-emerald-50 border border-emerald-200 flex items-center gap-2 text-xs font-bold text-emerald-800">
                <Crown className="w-4 h-4" />
                <span>FARE Premium Active (Ad-Free + Full History & Alerts)</span>
              </div>
            )}

            <div className="grid grid-cols-3 gap-2">
              <button
                type="button"
                onClick={onExportData}
                className="py-2 rounded-xl bg-subtle hover:bg-gray-200 text-[11px] font-semibold text-ink flex items-center justify-center gap-1"
              >
                <Download className="w-3.5 h-3.5" />
                <span>Export Data</span>
              </button>
              <button
                type="button"
                onClick={onLogout}
                className="py-2 rounded-xl bg-subtle hover:bg-gray-200 text-[11px] font-semibold text-ink flex items-center justify-center gap-1"
              >
                <LogOut className="w-3.5 h-3.5" />
                <span>Sign Out</span>
              </button>
              <button
                type="button"
                onClick={onDeleteAccount}
                className="py-2 rounded-xl bg-red-50 hover:bg-red-100 text-[11px] font-semibold text-red-700 flex items-center justify-center gap-1"
              >
                <Trash2 className="w-3.5 h-3.5" />
                <span>Delete</span>
              </button>
            </div>
          </div>
        )}

        {/* DPDP Act 2023 Granular Privacy Controls */}
        <div className="p-3.5 rounded-2xl bg-subtle border border-line space-y-2.5">
          <div className="flex items-center gap-1.5 text-xs font-bold text-ink">
            <ShieldCheck className="w-4 h-4 text-brand" />
            <span>Privacy & Consent (India DPDP Act 2023)</span>
          </div>

          {[
            {
              key: 'location_search',
              label: 'Location Search & Pickup Detection',
              desc: 'Used solely to find nearby localities and calculate route distances.',
            },
            {
              key: 'history_retention',
              label: 'Save Search & Comparison History',
              desc: 'Store recent trips locally or in your account for quick reload.',
            },
            {
              key: 'analytics',
              label: 'Privacy-Safe Product Analytics',
              desc: 'Help measure quote speed and provider outages without selling personal data.',
            },
          ].map((item) => (
            <label key={item.key} className="flex items-start justify-between gap-3 cursor-pointer">
              <div>
                <p className="text-[11.5px] font-semibold text-ink">{item.label}</p>
                <p className="text-[10px] text-muted">{item.desc}</p>
              </div>
              <input
                type="checkbox"
                checked={Boolean(activeConsents[item.key])}
                onChange={() => toggleConsent(item.key)}
                className="mt-1 accent-brand w-4 h-4"
              />
            </label>
          ))}

          <div className="pt-2 border-t border-line text-[10px] text-muted leading-relaxed">
            <strong>Privacy Policy &amp; Terms:</strong> FARE acts solely as a price-comparison and redirection layer. Location coordinates are processed only with your consent to fetch route distances and quotes. Bookings, payments, and rides occur directly on the chosen provider&apos;s platform. You may export or permanently delete your account and history at any time.
          </div>
        </div>
      </div>
    </div>
  );
}
