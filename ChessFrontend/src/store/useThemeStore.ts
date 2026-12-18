import { create } from 'zustand';
import { WALLPAPER_PRESETS } from '../lib/wallpaper';

interface ThemeState {
  presetId: string;
  seedHex: string;
  lightMode: boolean;
  adaptiveTint: boolean;
  soundEnabled: boolean;
  selectPreset: (id: string) => void;
  toggleLightMode: () => void;
  toggleAdaptiveTint: () => void;
  toggleSound: () => void;
  applyToDom: () => void;
}

const DEFAULT_PRESET = WALLPAPER_PRESETS[1]; // Cobalt

export const useThemeStore = create<ThemeState>((set, get) => ({
  presetId: DEFAULT_PRESET.id,
  seedHex: DEFAULT_PRESET.seed,
  lightMode: DEFAULT_PRESET.lightDefault,
  adaptiveTint: true,
  soundEnabled: true,

  selectPreset: (id) => {
    const preset = WALLPAPER_PRESETS.find((p) => p.id === id);
    if (!preset) return;
    set({
      presetId: preset.id,
      seedHex: preset.seed,
      lightMode: preset.lightDefault,
    });
    get().applyToDom();
  },

  toggleLightMode: () => {
    set((s) => ({ lightMode: !s.lightMode }));
    get().applyToDom();
  },

  toggleAdaptiveTint: () => {
    set((s) => ({ adaptiveTint: !s.adaptiveTint }));
    get().applyToDom();
  },

  toggleSound: () => set((s) => ({ soundEnabled: !s.soundEnabled })),

  applyToDom: () => {
    const { seedHex, lightMode, adaptiveTint } = get();
    const root = document.documentElement;
    root.style.setProperty('--wallpaper-seed', seedHex);
    root.style.setProperty('--tint-strength', adaptiveTint ? '1' : '0');
    root.classList.toggle('light-lucent', lightMode);
  },
}));
