import { useEffect, useMemo } from 'react';
import type { Color, Key } from '@lichess-org/chessground/types';
import { AuthWidget } from './components/AuthWidget';
import { ChessBoardPanel } from './components/ChessBoardPanel';
import { EvalMatrix } from './components/EvalMatrix';
import { LobbyBrowserWidget } from './components/LobbyBrowserWidget';
import { LobbyRoomWidgets } from './components/LobbyRoomWidgets';
import { SandboxWidgets } from './components/SandboxWidgets';
import { TopBar } from './components/TopBar';
import { getPlayerSide } from './lib/chess-helpers';
import { WALLPAPER_PRESETS } from './lib/wallpaper';
import { useAuthStore } from './store/useAuthStore';
import { getSavedActiveLobbyId, useGameStore } from './store/useGameStore';
import { useThemeStore } from './store/useThemeStore';

const STARTING_FEN = 'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1';

export function App() {
  const { presetId, applyToDom } = useThemeStore();
  const { user, hydrate } = useAuthStore();
  const {
    mode,
    flipped,
    activeLobby,
    serverMoves,
    sandboxFen,
    sandboxLastMove,
    sandboxVsBot,
    sandboxBotThinking,
    openLobby,
    submitOnlineMove,
    makeSandboxMove,
  } = useGameStore();

  useEffect(() => {
    applyToDom();
    void hydrate();
  }, [applyToDom, hydrate]);

  // Auto-reconnect to active lobby after F5 reload (cancels 20s disconnect countdown)
  useEffect(() => {
    if (!user || mode !== 'online' || activeLobby) return;
    const savedLobbyId = getSavedActiveLobbyId();
    if (savedLobbyId) {
      void openLobby(savedLobbyId, false);
    }
  }, [user, mode, activeLobby, openLobby]);

  const wallpaperStyle = useMemo(() => {
    const preset = WALLPAPER_PRESETS.find((p) => p.id === presetId) ?? WALLPAPER_PRESETS[0];
    return { backgroundImage: preset.backgroundCss };
  }, [presetId]);

  // Board props depend on Online Lobby vs Local Sandbox
  const isOnline = mode === 'online';
  const currentFen = isOnline ? (activeLobby?.fen ?? STARTING_FEN) : sandboxFen;

  const lastServerMove = serverMoves[serverMoves.length - 1];
  const lastMove: [Key, Key] | null = isOnline
    ? lastServerMove
      ? [lastServerMove.from_square as Key, lastServerMove.to_square as Key]
      : null
    : sandboxLastMove;

  const mySide = isOnline && activeLobby
    ? getPlayerSide(user?.id, activeLobby.player_white_id, activeLobby.player_black_id)
    : null;

  const boardDisabled = isOnline
    ? !activeLobby || activeLobby.status !== 'active' || !mySide || activeLobby.turn !== mySide
    : sandboxBotThinking;

  const movableColor: Color | 'both' | undefined = isOnline
    ? mySide ?? undefined
    : sandboxVsBot
      ? 'white'
      : 'both';

  const orientation = flipped ? 'black' : 'white';

  return (
    <div className="min-h-screen relative">
      {/* Adaptive Wallpaper Backdrop + Dot-Matrix Microgrid */}
      <div className="wallpaper-layer" style={wallpaperStyle} />
      <div className="dot-field-layer" />

      <div className="relative z-10 max-w-6xl mx-auto px-3 sm:px-5 py-4 space-y-3">
        <TopBar />

        <main className="grid grid-cols-1 lg:grid-cols-12 gap-3 items-start">
          {/* LEFT: Vertical Glyph Eval Widget + Strictly Monochrome Bauhaus Board */}
          <section className="lg:col-span-7 flex gap-2.5 items-stretch">
            <EvalMatrix fen={currentFen} />
            <div className="flex-1 min-w-0">
              <ChessBoardPanel
                fen={currentFen}
                orientation={orientation}
                movableColor={movableColor}
                lastMove={lastMove}
                disabled={boardDisabled}
                onMove={(from, to, promotion) =>
                  isOnline
                    ? submitOnlineMove(from, to, promotion)
                    : makeSandboxMove(from, to, promotion)
                }
              />
            </div>
          </section>

          {/* RIGHT: Frosted Glass Modular Widget Stack */}
          <aside className="lg:col-span-5 space-y-3">
            {mode === 'sandbox' ? (
              <SandboxWidgets />
            ) : !user ? (
              <AuthWidget />
            ) : activeLobby ? (
              <LobbyRoomWidgets />
            ) : (
              <LobbyBrowserWidget />
            )}
          </aside>
        </main>
      </div>
    </div>
  );
}

export default App;
