/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      fontFamily: {
        sans: ['Inter', 'system-ui', '-apple-system', 'sans-serif'],
      },
      colors: {
        brand: {
          DEFAULT: '#16A34A',
          dark: '#15803D',
          soft: '#DCFCE7',
        },
        ink: '#171717',
        muted: '#737373',
        subtle: '#F5F6F5',
        line: '#E5E7EB',
      },
      boxShadow: {
        card: '0 16px 40px -12px rgba(0, 0, 0, 0.22), 0 4px 14px -4px rgba(0, 0, 0, 0.08)',
        dropdown: '0 12px 28px -6px rgba(0, 0, 0, 0.16), 0 2px 8px -2px rgba(0, 0, 0, 0.06)',
        float: '0 8px 24px -6px rgba(0, 0, 0, 0.2)',
        nav: '0 12px 32px -8px rgba(0, 0, 0, 0.26)',
      },
    },
  },
  plugins: [],
};
