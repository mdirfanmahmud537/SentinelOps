/** @type {import('tailwindcss').Config} */
export default {
  darkMode: 'class',
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: { extend: {
    colors: { bg:'#090B0F', bg2:'#10141C', card:'#151A23', accent:'#10B981', accent2:'#3B82F6', critical:'#EF4444', warning:'#F59E0B', ink:'#F1F5F9', muted:'#94A3B8' },
    fontFamily: { sans:['Inter','system-ui','sans-serif'], mono:['JetBrains Mono','monospace'] },
  } },
  plugins: [
    // The app toggles a `light` class on <html>; without this variant every
    // `light:` utility in the codebase was silently dead CSS.
    ({ addVariant }) => addVariant('light', '.light &'),
  ],
}
