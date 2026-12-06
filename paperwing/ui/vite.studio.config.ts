// Builds the studio (studio/, served at /studio/): the unified studio around Paperwing's pipeline. It shows Paperwing's
// own components where they do the same job (the Screening Room, the story and cast screens) through the same plugin
// as the front page, and swaps upstream's apiClient.ts so their paid buttons point to Run (overrides/apiClient.studio.ts).
import tailwindcss from '@tailwindcss/vite';
import react from '@vitejs/plugin-react';
import path from 'node:path';
import { defineConfig } from 'vite';
import { here, paperwingHosted, up } from './plugin.ts';

export default defineConfig({
  root: path.join(here, 'studio'),
  base: '/studio/',
  publicDir: false,
  plugins: [
    paperwingHosted({ extraOverrides: { 'src/utils/apiClient.ts': 'apiClient.studio.ts' }, html: false }),
    react(),
    tailwindcss(),
  ],
  resolve: { alias: { '@': up } },
  build: { outDir: path.join(here, 'dist', 'studio'), emptyOutDir: true, target: 'es2022', sourcemap: false },
  server: {
    proxy: {
      '/api': process.env.PAPERWING_API || 'http://127.0.0.1:8765',
      '/devmedia': process.env.PAPERWING_API || 'http://127.0.0.1:8765',
    },
  },
});
