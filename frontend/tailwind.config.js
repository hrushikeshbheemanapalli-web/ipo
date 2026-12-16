/** @type {import('tailwindcss').Config} */
export default {
  darkMode: "class",
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      fontFamily: {
        sans: ['"Fira Sans"', "system-ui", "sans-serif"],
        mono: ['"Fira Code"', "ui-monospace", "monospace"],
      },
      colors: {
        surface: {
          dark: "#020617",
          card: "#0E1223",
          muted: "#1A1E2F",
          border: "#334155",
        },
      },
    },
  },
  plugins: [],
};
