// 主题配置

export const themes = {
  minimal: {
    name: '极简',
    colors: {
      background: '#ffffff',
      foreground: '#0f172a',
      card: '#f8fafc',
      cardForeground: '#0f172a',
      primary: '#3b82f6',
      primaryForeground: '#ffffff',
      secondary: '#f1f5f9',
      secondaryForeground: '#475569',
      muted: '#f1f5f9',
      mutedForeground: '#64748b',
      accent: '#3b82f6',
      accentForeground: '#ffffff',
      border: '#e2e8f0',
      ring: '#3b82f6',
    },
    fonts: {
      sans: ['Inter', 'system-ui', 'sans-serif'],
      serif: ['Georgia', 'serif'],
    },
    borderRadius: '0.5rem',
  },
  
  cyberpunk: {
    name: '赛博朋克',
    colors: {
      background: '#0a0a0f',
      foreground: '#e2e8f0',
      card: '#1a1a2e',
      cardForeground: '#e2e8f0',
      primary: '#00f5ff',
      primaryForeground: '#0a0a0f',
      secondary: '#16213e',
      secondaryForeground: '#a5b4fc',
      muted: '#1e1e3f',
      mutedForeground: '#64748b',
      accent: '#ff00ff',
      accentForeground: '#ffffff',
      border: '#2d2d5a',
      ring: '#00f5ff',
    },
    fonts: {
      sans: ['Orbitron', 'Share Tech Mono', 'monospace'],
      serif: ['Courier New', 'monospace'],
    },
    borderRadius: '0px',
  },
  
  book: {
    name: '书本',
    colors: {
      background: '#faf8f5',
      foreground: '#2d2a26',
      card: '#fffef9',
      cardForeground: '#2d2a26',
      primary: '#8b4513',
      primaryForeground: '#ffffff',
      secondary: '#f5f0e6',
      secondaryForeground: '#5c4d3c',
      muted: '#f0e8d8',
      mutedForeground: '#8b7355',
      accent: '#d4a574',
      accentForeground: '#2d2a26',
      border: '#d4c4a8',
      ring: '#8b4513',
    },
    fonts: {
      sans: ['Noto Serif SC', 'Georgia', 'serif'],
      serif: ['Noto Serif SC', 'Georgia', 'serif'],
    },
    borderRadius: '0.25rem',
  },

  dark: {
    name: '暗黑',
    colors: {
      background: '#0f172a',
      foreground: '#f1f5f9',
      card: '#1e293b',
      cardForeground: '#f1f5f9',
      primary: '#3b82f6',
      primaryForeground: '#ffffff',
      secondary: '#334155',
      secondaryForeground: '#cbd5e1',
      muted: '#1e293b',
      mutedForeground: '#94a3b8',
      accent: '#3b82f6',
      accentForeground: '#ffffff',
      border: '#334155',
      ring: '#3b82f6',
    },
    fonts: {
      sans: ['Inter', 'system-ui', 'sans-serif'],
      serif: ['Georgia', 'serif'],
    },
    borderRadius: '0.5rem',
  },
};

export type ThemeName = keyof typeof themes;
export type ThemeColors = typeof themes.minimal.colors;
