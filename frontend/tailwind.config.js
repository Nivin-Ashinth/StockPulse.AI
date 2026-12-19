/** @type {import('tailwindcss').Config} */
export default {
  darkMode: 'class',
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        navy: {
          950: '#050814',
          900: '#0a0f1f',
          850: '#0f1629',
          800: '#131c33',
          700: '#1c2847',
        },
        electric: {
          blue: '#3b82f6',
          cyan: '#06b6d4',
          violet: '#8b5cf6',
        },
        market: {
          up: '#10b981',
          down: '#ef4444',
          warn: '#f59e0b',
        },
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', '-apple-system', 'sans-serif'],
        mono: ['JetBrains Mono', 'ui-monospace', 'SFMono-Regular', 'monospace'],
      },
    },
  },
  plugins: [],
}
