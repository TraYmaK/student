/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        brand: {
          50: "#eef4ff",
          100: "#dbe6ff",
          200: "#bfd2ff",
          300: "#93b4ff",
          400: "#5f8bff",
          500: "#3b66f6",
          600: "#2549e8",
          700: "#1d3ac9",
          800: "#1e33a1",
          900: "#1d2f7f",
          950: "#151f4d"
        }
      },
      boxShadow: {
        card: "0 12px 32px -18px rgba(21, 31, 77, 0.35)",
        lift: "0 20px 45px -20px rgba(21, 31, 77, 0.45)"
      },
      fontFamily: {
        sans: ["Inter", "ui-sans-serif", "system-ui", "-apple-system", "Segoe UI", "sans-serif"]
      }
    }
  },
  plugins: []
};
