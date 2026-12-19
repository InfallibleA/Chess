import { type FormEvent, useState } from 'react';
import { ArrowRight, ShieldAlert } from 'lucide-react';
import { GoogleSignInButton } from './GoogleSignInButton';
import { playTactileSound } from '../lib/sound';
import { useAuthStore } from '../store/useAuthStore';
import { useGameStore } from '../store/useGameStore';
import { useThemeStore } from '../store/useThemeStore';

export function AuthWidget() {
  const [tab, setTab] = useState<'login' | 'register'>('login');
  const [loginInput, setLoginInput] = useState('');
  const [passwordInput, setPasswordInput] = useState('');

  const { login, register, loading, error, clearError, gatewayStatus } = useAuthStore();
  const { setMode } = useGameStore();
  const { soundEnabled } = useThemeStore();

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    playTactileSound('click', soundEnabled);
    if (tab === 'login') {
      await login(loginInput, passwordInput);
    } else {
      await register(loginInput, passwordInput);
    }
  };

  return (
    <div className="lucent-widget p-5 space-y-4">
      <div className="flex items-center justify-between gap-2">
        <div>
          <span className="text-xs font-mono-tabular uppercase tracking-wider text-[var(--ink-muted)]">
            AUTH // JWT BEARER
          </span>
          <h2 className="font-dot text-lg font-bold tracking-wider uppercase mt-0.5">
            {tab === 'login' ? 'SIGN IN' : 'NEW ACCOUNT'}
          </h2>
        </div>

        <div className="flex items-center p-0.5 rounded-full border border-[var(--glass-border)] bg-[var(--glass-surface-strong)]">
          <button
            type="button"
            onClick={() => {
              clearError();
              setTab('login');
            }}
            className={`px-3 py-1 rounded-full text-xs font-mono-tabular uppercase cursor-pointer ${
              tab === 'login'
                ? 'bg-[var(--accent-pill-bg)] text-[var(--accent-pill-fg)]'
                : 'text-[var(--ink-secondary)]'
            }`}
          >
            LOGIN
          </button>
          <button
            type="button"
            onClick={() => {
              clearError();
              setTab('register');
            }}
            className={`px-3 py-1 rounded-full text-xs font-mono-tabular uppercase cursor-pointer ${
              tab === 'register'
                ? 'bg-[var(--accent-pill-bg)] text-[var(--accent-pill-fg)]'
                : 'text-[var(--ink-secondary)]'
            }`}
          >
            REG
          </button>
        </div>
      </div>

      {gatewayStatus === 'offline' && (
        <div className="rounded-xl border border-[#D71921]/50 bg-[#D71921]/10 px-3 py-2.5 text-xs text-[var(--ink-primary)] space-y-2">
          <div className="flex items-center gap-2 font-mono-tabular uppercase text-[#D71921]">
            <ShieldAlert className="w-4 h-4 shrink-0" />
            API-GATEWAY OFFLINE
          </div>
          <p className="text-[var(--ink-secondary)] leading-relaxed">
            Бэкенд сейчас не отвечает на <code className="font-mono-tabular">/health</code>. Вы можете запустить Docker-стек или протестировать доску в локальной песочнице.
          </p>
          <button
            type="button"
            onClick={() => setMode('sandbox')}
            className="ui-pill is-active px-3 py-1 text-xs font-mono-tabular uppercase"
          >
            OPEN SANDBOX
            <ArrowRight className="w-3.5 h-3.5" />
          </button>
        </div>
      )}

      <form onSubmit={handleSubmit} className="space-y-3">
        <div className="space-y-1">
          <label className="block text-xs font-mono-tabular uppercase text-[var(--ink-muted)]">
            LOGIN (MIN 3)
          </label>
          <input
            type="text"
            required
            minLength={3}
            maxLength={255}
            value={loginInput}
            onChange={(e) => setLoginInput(e.target.value)}
            placeholder="player_01"
            className="ui-input font-mono-tabular"
          />
        </div>

        <div className="space-y-1">
          <label className="block text-xs font-mono-tabular uppercase text-[var(--ink-muted)]">
            PASSWORD (MIN 8)
          </label>
          <input
            type="password"
            required
            minLength={8}
            maxLength={128}
            value={passwordInput}
            onChange={(e) => setPasswordInput(e.target.value)}
            placeholder="••••••••"
            className="ui-input font-mono-tabular"
          />
        </div>

        {error && (
          <div className="rounded-xl border border-[#D71921] bg-[#D71921]/15 px-3 py-2 text-xs text-[var(--ink-primary)]">
            {error}
          </div>
        )}

        <button
          type="submit"
          disabled={loading}
          className="ui-pill is-active w-full py-2.5 text-xs font-mono-tabular uppercase tracking-wider"
        >
          {loading ? 'CONNECTING...' : tab === 'login' ? 'ENTER LOBBY' : 'CREATE & ENTER'}
        </button>
      </form>

      <div className="flex items-center gap-3">
        <div className="h-px flex-1 bg-[var(--glass-border)]" />
        <span className="text-[11px] font-mono-tabular uppercase text-[var(--ink-muted)]">OR</span>
        <div className="h-px flex-1 bg-[var(--glass-border)]" />
      </div>

      <GoogleSignInButton />
    </div>
  );
}
