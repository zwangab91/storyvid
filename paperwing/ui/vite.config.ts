// Builds Paperwing Studio's own screens (upstream/, copied unchanged by scripts/sync_paperwing_ui.sh), hosted at
// /paperwing/ (the site's front page is the studio, vite.studio.config.ts). What differs from upstream is in plugin.ts
// and overrides/.
import tailwindcss from '@tailwindcss/vite';
import react from '@vitejs/plugin-react';
import path from 'node:path';
import { defineConfig } from 'vite';
import { here, paperwingHosted, up } from './plugin.ts';

export default defineConfig({
  root: up,
  base: '/paperwing/',
  publicDir: false,
  plugins: [paperwingHosted(), react(), tailwindcss()],
  resolve: { alias: { '@': up } },
  build: { outDir: path.join(here, 'dist', 'paperwing'), emptyOutDir: true, target: 'es2022', sourcemap: false },
  server: { proxy: { '/api': process.env.PAPERWING_API || 'http://127.0.0.1:8765' } },
});
