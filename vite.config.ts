import { defineConfig } from 'vite';
import solid from '@solidjs/vite-plugin';

// SSR start mode with 'async' rendering: every page is a complete HTML document,
// which scripts/prerender.mjs saves as static files after the build.
export default defineConfig({
  plugins: [solid({ start: { renderMode: 'async' }, ssr: true })],
});
