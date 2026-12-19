import { LogOut, Moon, Sun, Volume2, VolumeX } from 'lucide-react';
import { playTactileSound } from '../lib/sound';
import { WALLPAPER_PRESETS } from '../lib/wallpaper';
import { useAuthStore } from '../store/useAuthStore';
import { useGameStore } from '../store/useGameStore';
import { useThemeStore } from '../store/useThemeStore';

export function TopBar() {
  const {
    presetId,
    lightMode,
    adaptiveTint,
    soundEnabled,
    selectPreset,
    toggleLightMode,
    toggleAdaptiveTint,
    toggleSound,
  } = useThemeStore();

  const { user, logout } = useAuthStore();
  const { mode, setMode, prepareForLogout } = useGameStore();

  return (
    <header className="lucent-widget px-4 py-3 flex flex-wrap items-center justify-between gap-3">
      {/* Brand */}
      <div className="flex items-center gap-2.5 min-w-0">
        <span
          className="inline-flex items-center justify-center w-8 h-8 rounded-xl border border-[var(--glass-border)] bg-[var(--glass-surface-strong)] shrink-0"
          aria-hidden="true"
        >
          <svg
            viewBox="0 0 48 48"
            className="w-5 h-5 text-[var(--ink-primary)]"
            fill="none"
            xmlns="http://www.w3.org/2000/svg"
          >
            <path
              d="M14 38.5 H34 L33 34 C33 27 35 20 31.5 14.5 C29.5 11.4 26 9.6 22.8 9.2 L20.5 6.5 L19.2 10.2 C16.4 11.4 13.6 14.2 11.4 18.2 C10.6 19.6 11.2 21.6 12.8 22.3 L15.5 23.2 C17 23.6 18.5 22.6 19.7 21.4 C21.2 19.8 22.4 19.6 23.2 20.4 C23.6 23.2 19.4 26.5 16.5 30.2 C15 32.1 14.3 34.8 14 38.5 Z"
              fill="currentColor"
              fillOpacity="0.14"
              stroke="currentColor"
              strokeWidth="2.4"
              strokeLinejoin="round"
            />
            <rect x="11.5" y="38.5" width="25" height="3.5" rx="1.2" fill="currentColor" />
            <circle cx="19.5" cy="14.6" r="1.7" fill="#D71921" />
          </svg>
        </span>
        <span className="font-dot text-lg sm:text-xl font-bold tracking-widest uppercase select-none">
          CHESS
        </span>
      </div>

      {/* Mode Switch + Wallpaper & Lucent Controls */}
      <div className="flex flex-wrap items-center gap-2">
        {/* Online / Sandbox Switch */}
        <div className="flex items-center p-0.5 rounded-full border border-[var(--glass-border)] bg-[var(--glass-surface-strong)]">
          <button
            type="button"
            onClick={() => {
              playTactileSound('click', soundEnabled);
              setMode('online');
            }}
            className={`px-3 py-1 rounded-full text-xs font-mono-tabular uppercase transition cursor-pointer ${
              mode === 'online'
                ? 'bg-[var(--accent-pill-bg)] text-[var(--accent-pill-fg)]'
                : 'text-[var(--ink-secondary)] hover:text-[var(--ink-primary)]'
            }`}
          >
            ONLINE
          </button>
          <button
            type="button"
            onClick={() => {
              playTactileSound('click', soundEnabled);
              setMode('sandbox');
            }}
            className={`px-3 py-1 rounded-full text-xs font-mono-tabular uppercase transition cursor-pointer ${
              mode === 'sandbox'
                ? 'bg-[var(--accent-pill-bg)] text-[var(--accent-pill-fg)]'
                : 'text-[var(--ink-secondary)] hover:text-[var(--ink-primary)]'
            }`}
          >
            SANDBOX
          </button>
        </div>

        {/* Wallpaper Swatches */}
        <div className="flex items-center gap-1.5 px-2.5 py-1 rounded-full border border-[var(--glass-border)] bg-[var(--glass-surface-strong)]">
          {WALLPAPER_PRESETS.map((wp) => {
            const active = presetId === wp.id;
            return (
              <button
                key={wp.id}
                type="button"
                title={wp.label}
                onClick={() => {
                  playTactileSound('click', soundEnabled);
                  selectPreset(wp.id);
                }}
                className={`w-5 h-5 rounded-full cursor-pointer transition-transform hover:scale-110 ${
                  active ? 'ring-2 ring-[var(--ink-primary)] ring-offset-1 ring-offset-transparent' : ''
                }`}
                style={{ background: wp.swatch }}
              />
            );
          })}
        </div>

        <button
          type="button"
          onClick={() => {
            playTactileSound('click', soundEnabled);
            toggleLightMode();
          }}
          className="ui-pill px-2.5 py-1.5 text-xs font-mono-tabular uppercase"
          title="Переключить Dark / Light Lucent"
        >
          {lightMode ? <Sun className="w-3.5 h-3.5" /> : <Moon className="w-3.5 h-3.5" />}
        </button>

        <button
          type="button"
          onClick={() => {
            playTactileSound('click', soundEnabled);
            toggleAdaptiveTint();
          }}
          className={`ui-pill px-3 py-1 text-xs font-mono-tabular uppercase ${adaptiveTint ? 'is-active' : ''}`}
          title="Адаптивный оттенок виджетов под обои vs чистый монохром"
        >
          {adaptiveTint ? 'ADAPTIVE' : 'MONO'}
        </button>

        <button
          type="button"
          onClick={() => {
            const next = !soundEnabled;
            toggleSound();
            if (next) playTactileSound('click', true);
          }}
          className={`ui-pill px-2.5 py-1.5 text-xs font-mono-tabular ${soundEnabled ? 'is-active' : ''}`}
          title="Тактильный звук ходов"
        >
          {soundEnabled ? <Volume2 className="w-3.5 h-3.5" /> : <VolumeX className="w-3.5 h-3.5" />}
        </button>

        {user && (
          <div className="flex items-center gap-1.5 pl-1">
            <span className="text-xs font-mono-tabular text-[var(--ink-secondary)] hidden sm:inline">
              @{user.login}
            </span>
            <button
              type="button"
              onClick={() => {
                playTactileSound('click', soundEnabled);
                void prepareForLogout().finally(() => logout());
              }}
              className="ui-pill px-2.5 py-1.5 text-xs font-mono-tabular"
              title="Выйти из аккаунта"
            >
              <LogOut className="w-3.5 h-3.5" />
            </button>
          </div>
        )}
      </div>
    </header>
  );
}
