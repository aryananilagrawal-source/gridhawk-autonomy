/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        aero: {
          bg: '#080D18',
          surface: '#0E1726',
          panel: '#121E30',
          elevated: '#18263A',
          accent: '#45B8F5',
          teal: '#45D6B0',
          warn: '#F2B84B',
          crit: '#EF6464',
          text: '#E9F0FA',
          muted: '#8D9CB1',
        },
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', 'sans-serif'],
        mono: ['JetBrains Mono', 'ui-monospace', 'monospace'],
      },
    },
  },
  plugins: [],
};
