import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
import cssInjectedByJs from 'vite-plugin-css-injected-by-js';

export default defineConfig({
  plugins: [
    react(),
    cssInjectedByJs({
      injectCodeFunction: function injectCss(css: string) {
        const add = () => {
          const el = document.createElement('style');
          el.textContent = css;
          (document.head || document.documentElement).appendChild(el);
        };
        if (document.head) add();
        else document.addEventListener('DOMContentLoaded', add);
      },
    }),
  ],
  define: { 'process.env.NODE_ENV': '"production"' },
  css: { modules: { generateScopedName: 'pn_[local]_[hash:base64:5]' } },
  build: {
    target: 'chrome110',
    lib: { entry: 'src/main.tsx', name: 'Primenot', formats: ['iife'], fileName: () => 'primenot.js' },
    rollupOptions: { output: { inlineDynamicImports: true } },
  },
});
