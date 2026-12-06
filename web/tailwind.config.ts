import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        brand: {
          50: "#e7f2f4",
          500: "#1B7F8E",
          600: "#0F5A68",
          700: "#0B3C49",
        },
      },
    },
  },
  plugins: [],
};

export default config;
