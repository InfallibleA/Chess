export interface WallpaperPreset {
  id: string;
  label: string;
  seed: string;
  lightDefault: boolean;
  swatch: string;
  backgroundCss: string;
}

export const WALLPAPER_PRESETS: WallpaperPreset[] = [
  {
    id: 'obsidian',
    label: 'Obsidian',
    seed: '#8A94A6',
    lightDefault: false,
    swatch: 'radial-gradient(circle at 30% 30%, #64748B, #0A0C10)',
    backgroundCss:
      'radial-gradient(circle at 18% 20%, rgba(138,148,166,0.28) 0%, transparent 45%), radial-gradient(circle at 82% 78%, rgba(255,255,255,0.09) 0%, transparent 48%), linear-gradient(140deg, #060608 0%, #12141A 55%, #070709 100%)',
  },
  {
    id: 'cobalt',
    label: 'Cobalt',
    seed: '#4F7CFF',
    lightDefault: false,
    swatch: 'radial-gradient(circle at 30% 30%, #4F7CFF, #0C1433)',
    backgroundCss:
      'radial-gradient(circle at 22% 18%, rgba(79,124,255,0.44) 0%, transparent 46%), radial-gradient(circle at 78% 82%, rgba(92,160,255,0.24) 0%, transparent 50%), linear-gradient(135deg, #070A16 0%, #0E1730 52%, #070912 100%)',
  },
  {
    id: 'sage',
    label: 'Sage',
    seed: '#6FA884',
    lightDefault: false,
    swatch: 'radial-gradient(circle at 30% 30%, #6FA884, #0F1D17)',
    backgroundCss:
      'radial-gradient(circle at 26% 24%, rgba(111,168,132,0.38) 0%, transparent 48%), radial-gradient(circle at 80% 72%, rgba(154,210,174,0.18) 0%, transparent 52%), linear-gradient(135deg, #080E0B 0%, #122119 52%, #070B09 100%)',
  },
  {
    id: 'amber',
    label: 'Tungsten',
    seed: '#DF8B49',
    lightDefault: false,
    swatch: 'radial-gradient(circle at 30% 30%, #DF8B49, #241309)',
    backgroundCss:
      'radial-gradient(circle at 24% 20%, rgba(223,139,73,0.40) 0%, transparent 48%), radial-gradient(circle at 76% 80%, rgba(242,175,112,0.20) 0%, transparent 50%), linear-gradient(135deg, #100906 0%, #24140B 52%, #0C0705 100%)',
  },
  {
    id: 'alabaster',
    label: 'Alabaster',
    seed: '#8D95A5',
    lightDefault: true,
    swatch: 'radial-gradient(circle at 30% 30%, #FFFFFF, #B8BCC8)',
    backgroundCss:
      'radial-gradient(circle at 22% 20%, rgba(141,149,165,0.32) 0%, transparent 48%), radial-gradient(circle at 80% 78%, rgba(255,255,255,0.95) 0%, transparent 52%), linear-gradient(135deg, #DDE0E7 0%, #F2F3F6 50%, #D9DDE5 100%)',
  },
];
