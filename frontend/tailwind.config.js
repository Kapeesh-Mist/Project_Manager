/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        dark: {
          900: "#090A0F",
          800: "#0F111A",
          700: "#1A1D2C",
          600: "#24293E",
          500: "#363D5C"
        },
        brand: {
          emerald: "#10B981",
          violet: "#8B5CF6",
          blue: "#3B82F6",
          pink: "#EC4899",
          yellow: "#F59E0B"
        }
      },
      fontFamily: {
        sans: ['Outfit', 'Inter', 'system-ui', 'sans-serif'],
        mono: ['Fira Code', 'monospace']
      },
      animation: {
        'pulse-slow': 'pulse 4s cubic-bezier(0.4, 0, 0.6, 1) infinite',
      }
    },
  },
  plugins: [],
}
