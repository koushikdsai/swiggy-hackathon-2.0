/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,jsx}'],
  theme: {
    extend: {
      colors: {
        brand: {
          DEFAULT: '#FC8019',
          dark: '#B34700',
          soft: '#FFF3E8'
        },
        surface: {
          page: '#FAF7F2',
          card: '#FFFFFF',
          muted: '#F3EDE4'
        },
        veg: '#16803C',
        nonveg: '#C43B2B'
      }
    }
  },
  plugins: []
};
