import { useEffect, useRef, useState } from 'react';
import { playTactileSound } from '../lib/sound';
import { useAuthStore } from '../store/useAuthStore';
import { useThemeStore } from '../store/useThemeStore';

interface GoogleCredentialResponse {
  credential?: string;
}

interface GoogleAccountsId {
  initialize: (config: {
    client_id: string;
    callback: (response: GoogleCredentialResponse) => void;
    auto_select?: boolean;
  }) => void;
  renderButton: (
    parent: HTMLElement,
    options: {
      theme?: 'outline' | 'filled_blue' | 'filled_black';
      size?: 'large' | 'medium' | 'small';
      shape?: 'rectangular' | 'pill' | 'circle' | 'square';
      text?: 'signin_with' | 'signup_with' | 'continue_with' | 'signin';
      width?: number;
      locale?: string;
    },
  ) => void;
}

declare global {
  interface Window {
    google?: {
      accounts?: {
        id?: GoogleAccountsId;
      };
    };
  }
}

const GSI_SCRIPT_SRC = 'https://accounts.google.com/gsi/client';
let gsiLoadPromise: Promise<void> | null = null;

function loadGoogleIdentityScript(): Promise<void> {
  if (window.google?.accounts?.id) return Promise.resolve();
  if (gsiLoadPromise) return gsiLoadPromise;

  gsiLoadPromise = new Promise<void>((resolve, reject) => {
    const existing = document.querySelector<HTMLScriptElement>(`script[src="${GSI_SCRIPT_SRC}"]`);
    if (existing) {
      existing.addEventListener('load', () => resolve(), { once: true });
      existing.addEventListener('error', () => reject(new Error('Google script failed')), { once: true });
      return;
    }
    const script = document.createElement('script');
    script.src = GSI_SCRIPT_SRC;
    script.async = true;
    script.defer = true;
    script.onload = () => resolve();
    script.onerror = () => {
      gsiLoadPromise = null;
      reject(new Error('Не удалось загрузить Google Identity Services'));
    };
    document.head.appendChild(script);
  });

  return gsiLoadPromise;
}

export function GoogleSignInButton() {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const { googleEnabled, googleClientId, loginWithGoogle, loading } = useAuthStore();
  const { lightMode, soundEnabled } = useThemeStore();
  const [scriptError, setScriptError] = useState<string | null>(null);

  useEffect(() => {
    if (!googleEnabled || !googleClientId) return;

    let cancelled = false;
    setScriptError(null);

    void loadGoogleIdentityScript()
      .then(() => {
        if (cancelled) return;
        const gsi = window.google?.accounts?.id;
        const container = containerRef.current;
        if (!gsi || !container) return;

        container.innerHTML = '';
        gsi.initialize({
          client_id: googleClientId,
          callback: (resp) => {
            if (!resp.credential) return;
            playTactileSound('click', soundEnabled);
            void loginWithGoogle(resp.credential);
          },
        });

        const width = Math.min(360, Math.max(220, container.clientWidth || 300));
        gsi.renderButton(container, {
          theme: lightMode ? 'outline' : 'filled_black',
          size: 'large',
          shape: 'pill',
          text: 'continue_with',
          width,
          locale: 'ru',
        });
      })
      .catch(() => {
        if (!cancelled) setScriptError('Не удалось загрузить скрипт Google Sign-In');
      });

    return () => {
      cancelled = true;
    };
  }, [googleEnabled, googleClientId, lightMode, loginWithGoogle, soundEnabled]);

  if (!googleEnabled || !googleClientId) {
    return (
      <div className="space-y-1.5">
        <button
          type="button"
          disabled
          className="ui-pill w-full py-2.5 text-xs font-mono-tabular uppercase tracking-wider"
          title="Задайте GOOGLE_CLIENT_ID в ChessBackend/.env"
        >
          <GoogleMark />
          CONTINUE WITH GOOGLE
        </button>
        <p className="text-[11px] font-mono-tabular text-center text-[var(--ink-muted)]">
          Укажите GOOGLE_CLIENT_ID в ChessBackend/.env
        </p>
      </div>
    );
  }

  return (
    <div className="space-y-1.5">
      <div
        ref={containerRef}
        className={`w-full flex justify-center min-h-[42px] ${loading ? 'opacity-50 pointer-events-none' : ''}`}
      />
      {scriptError && (
        <p className="text-[11px] font-mono-tabular text-center text-[#D71921]">{scriptError}</p>
      )}
    </div>
  );
}

function GoogleMark() {
  return (
    <svg viewBox="0 0 24 24" className="w-4 h-4 shrink-0" aria-hidden="true">
      <path
        fill="currentColor"
        d="M21.35 11.1H12v2.98h5.35c-.23 1.48-1.71 4.35-5.35 4.35-3.22 0-5.85-2.67-5.85-5.96s2.63-5.96 5.85-5.96c1.84 0 3.07.78 3.77 1.46l2.57-2.48C16.7 3.96 14.56 3 12 3 6.98 3 2.9 7.08 2.9 12.1S6.98 21.2 12 21.2c6.93 0 8.64-4.86 8.64-7.38 0-.5-.05-.88-.12-1.26l.83-1.46Z"
      />
    </svg>
  );
}
