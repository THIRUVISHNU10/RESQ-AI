/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  darkMode: 'class',
  theme: {
    extend: {
      fontFamily: {
        sans: ['Inter', 'system-ui', 'sans-serif'],
        display: ['Space Grotesk', 'Inter', 'system-ui', 'sans-serif'],
        mono: ['JetBrains Mono', 'ui-monospace', 'SFMono-Regular', 'monospace'],
      },
      colors: {
        navy: {
          950: '#040812',
          900: '#060b16',
          850: '#0a1120',
          800: '#0f172a',
        },
        charcoal: {
          900: '#0e1525',
          800: '#131d31',
          700: '#1a2740',
        },
        tactical: {
          cyan: '#00d8ff',
          blue: '#3b82f6',
          amber: '#facc15',
          orange: '#f97316',
          crimson: '#ef4444',
          emerald: '#10b981',
        },
      },
      boxShadow: {
        tactical: '0 0 0 1px rgba(0, 216, 255, 0.14), 0 12px 32px -12px rgba(0, 0, 0, 0.75)',
        glowCyan: '0 0 24px rgba(0, 216, 255, 0.18)',
        glowRed: '0 0 24px rgba(239, 68, 68, 0.22)',
      },
    },
  },
  plugins: [],
};
