// Builds Paperwing Studio's own screens (upstream/, copied unchanged by scripts/sync_paperwing_ui.sh) for the hosted
// studio. Two things differ from upstream, both here and in overrides/, so upstream/ can be re-synced as it is:
//   1. A few modules are swapped: where projects come from, IndexedDB project storage, Google Drive sign-in.
//   2. A few strings are patched: Eric Carle's name and the caterpillar pilot stay out of anything public
//      (CLAUDE.md). Each patch must match exactly once (or the stated number of times), so an upstream change that
//      moves the text stops the build instead of shipping it; the built files are then searched for the names.
import tailwindcss from '@tailwindcss/vite';
import react from '@vitejs/plugin-react';
import fs from 'node:fs';
import path from 'node:path';
import { defineConfig, type Plugin } from 'vite';

const here = import.meta.dirname;
const up = path.join(here, 'upstream');
const overridesDir = path.join(here, 'overrides');

const OVERRIDES: Record<string, string> = {
  'src/data/pilotStories.ts': 'pilotStories.ts',
  'src/utils/projectStorage.ts': 'projectStorage.ts',
  'src/utils/googleAuth.ts': 'googleAuth.ts',
};

type Patch = { find: string; replace: string; times?: number };
const PATCHES: Record<string, Patch[]> = {
  'src/components/PilotGallery.tsx': [
    {
      find: 'Inspired by Eric Carle’s <span className="italic text-[#18181B]">The Very Hungry Caterpillar</span>, this',
      replace: 'In a hand-painted tissue-paper collage style, this',
    },
    {
      find: 'alt="The Very Hungry Caterpillar hand-painted tissue-paper collage reference illustration"',
      replace: 'alt="Hand-painted tissue-paper collage illustration"',
    },
  ],
  'src/components/StageKeyframes.tsx': [
    { find: 'consistent 16:9 Eric Carle tissue-paper illustrations', replace: 'consistent 16:9 hand-painted tissue-paper illustrations' },
  ],
  'src/components/StageStyleBible.tsx': [
    { find: 'its own Eric Carle tissue-paper reference sheet', replace: 'its own hand-painted tissue-paper reference sheet' },
    { find: 'Eric Carle Collage Craft', replace: 'Tissue-Paper Collage Craft' },
  ],
  // Drive is off on this site (overrides/googleAuth.ts): say so where the panel offers it, and drop the "Unsynced
  // edits" badge, which here would only mean "not in Drive".
  'src/components/PipelineRail.tsx': [
    { find: '{hasUnsavedChanges && !isDriveBusy ? (', replace: '{false ? (' },
    {
      find: 'Sign in to sync or browse your cloud archives in Google Drive.',
      replace: 'Off on this site: these films are kept in storyvid’s own storage, with every version, not in Drive.',
    },
  ],
  'src/App.tsx': [{ find: "'pilot-caterpillar'", replace: "''", times: 2 }],
  'src/utils/audioLocales.ts': [
    { find: "project.id === 'pilot-caterpillar' || project.slug === 'very-hungry-caterpillar'", replace: 'false' },
    { find: "{ series: 'fables', project: 'very-hungry-caterpillar', autoSave: false }", replace: 'null' },
  ],
};

const HTML_PATCHES: Patch[] = [
  {
    find: 'in the hand-painted tissue-paper collage style of The Very Hungry Caterpillar,',
    replace: 'in a hand-painted tissue-paper collage style,',
  },
  { find: "in Eric Carle's hand-painted tissue-paper collage style.", replace: 'in a hand-painted tissue-paper collage style.' },
];

const FORBIDDEN = /eric\s*carle|caterpillar/i;

function applyPatches(text: string, patches: Patch[], where: string): string {
  for (const p of patches) {
    const n = text.split(p.find).length - 1;
    if (n !== (p.times ?? 1)) {
      throw new Error(`paperwing/ui patch for ${where}: expected ${p.times ?? 1} match(es) of ${JSON.stringify(p.find)}, found ${n}`);
    }
    text = text.split(p.find).join(p.replace);
  }
  return text;
}

function rel(id: string): string | null {
  const clean = id.split('?')[0];
  const r = path.relative(up, clean).split(path.sep).join('/');
  return r.startsWith('..') ? null : r;
}

function paperwingHosted(): Plugin {
  return {
    name: 'paperwing-hosted',
    enforce: 'pre',
    resolveId(source, importer) {
      if (!importer || !source.startsWith('.') || importer.startsWith(overridesDir)) return null;
      const base = path.resolve(path.dirname(importer.split('?')[0]), source);
      for (const ext of ['', '.ts', '.tsx']) {
        const r = rel(base + ext);
        if (r && OVERRIDES[r]) return path.join(overridesDir, OVERRIDES[r]);
      }
      return null;
    },
    transform(code, id) {
      const r = rel(id);
      return r && PATCHES[r] ? { code: applyPatches(code, PATCHES[r], r), map: null } : null;
    },
    transformIndexHtml(html) {
      return applyPatches(html, HTML_PATCHES, 'index.html');
    },
    writeBundle(options) {
      const out = options.dir!;
      const hits: string[] = [];
      const walk = (d: string) => {
        for (const e of fs.readdirSync(d, { withFileTypes: true })) {
          const p = path.join(d, e.name);
          if (e.isDirectory()) walk(p);
          else if (FORBIDDEN.test(e.name) || (/\.(html|js|css|json|txt|map)$/.test(e.name) && FORBIDDEN.test(fs.readFileSync(p, 'utf8')))) hits.push(path.relative(out, p));
        }
      };
      walk(out);
      if (hits.length) throw new Error(`paperwing/ui: Eric Carle or the caterpillar is in the built files: ${hits.join(', ')}`);
    },
  };
}

export default defineConfig({
  root: up,
  publicDir: false,
  plugins: [paperwingHosted(), react(), tailwindcss()],
  resolve: { alias: { '@': up } },
  build: { outDir: path.join(here, 'dist'), emptyOutDir: true, target: 'es2022', sourcemap: false },
  server: { proxy: { '/api': process.env.PAPERWING_API || 'http://127.0.0.1:8765' } },
});
