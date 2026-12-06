// The plugin both builds share (vite.config.ts: Paperwing Studio's own screens, the site at /paperwing/;
// vite.studio.config.ts: the earlier unified studio, retired). What differs from upstream is here and in overrides/,
// so upstream/ can be re-synced as it is:
//   1. A few modules are swapped: where projects come from (Google Cloud, through the site's API), project storage
//      (every change kept in the film's draft in Google Cloud; Save Version makes a version), Google Drive sign-in (off).
//   2. A few screens are patched: the rail's Google Drive panel becomes the Google Cloud panel
//      (overrides/StoragePanel.tsx); the Library is one list of every story, and opening a story goes to its versions
//      page (overrides/VersionsPage.tsx) first; a banner over the pipeline says when what is on screen is read-only.
//      Each patch must match exactly once (or the stated number of times), so an upstream change that moves the text
//      stops the build instead of shipping something half-patched.
// The site is private (middleware.ts): Paperwing's pilots, the caterpillar included, and its prompts stay in it.
import path from 'node:path';
import type { Plugin } from 'vite';

export const here = import.meta.dirname;
export const up = path.join(here, 'upstream');
const overridesDir = path.join(here, 'overrides');

const OVERRIDES: Record<string, string> = {
  'src/data/pilotStories.ts': 'pilotStories.ts',
  'src/utils/projectStorage.ts': 'projectStorage.ts',
  'src/utils/googleAuth.ts': 'googleAuth.ts',
};

type Patch = { find: string; replace: string; times?: number };
const PATCHES: Record<string, Patch[]> = {
  // One list of every story (Paperwing's pilots first, then the studio's other films), no "Custom Stories" section and
  // so no Delete: films are never deleted (CLAUDE.md). A story's card opens its versions page; the hero's "Open Active
  // Pipeline" still opens the pipeline straight away (onOpenActive).
  'src/components/PilotGallery.tsx': [
    {
      find: '  onOpenProject: (projectId: string) => void;\n',
      replace: '  onOpenProject: (projectId: string) => void;\n  onOpenActive?: (projectId: string) => void;\n',
    },
    { find: '  onOpenProject,\n  onOpenScreening,\n', replace: '  onOpenProject,\n  onOpenActive,\n  onOpenScreening,\n' },
    {
      find: '  const pilots = projects.filter((p) => p.isPilot);\n  const customProjects = projects.filter((p) => !p.isPilot);',
      replace: '  const pilots = projects;\n  const customProjects: StoryProject[] = [];',
    },
    {
      find: 'onClick={() => onOpenProject(activeProjectId || pilots[0]?.id)}',
      replace: 'onClick={() => (onOpenActive ?? onOpenProject)(activeProjectId || pilots[0]?.id)}',
    },
    { find: 'Four curated English and Chinese stories', replace: 'Curated English and Chinese stories' },
    { find: '>4 pilot suites ready<', replace: '>{pilots.length} story suites ready<' },
    {
      find: '<span className="font-mono">Pilot 0{idx + 1}</span>',
      replace: "<span className=\"font-mono\">{pilot.isPilot ? 'Pilot' : 'Story'} {String(idx + 1).padStart(2, '0')}</span>",
    },
    {
      find: 'src={pilot.coverImage}',
      replace: 'src={pilot.coverImage || pilot.scenes.find((s) => s.keyframeImage)?.keyframeImage || pilot.referenceSheetImage}',
    },
  ],
  // The versions page between the Library and the pipeline, the banner over the pipeline, and the Storage panel's
  // Versions button and #versions=<key> addresses (overrides/VersionsPage.tsx, overrides/nav.ts).
  'src/App.tsx': [
    {
      find: "import { createInitialPilotProjects } from './data/pilotStories';",
      replace:
        "import { createInitialPilotProjects } from './data/pilotStories';\n" +
        "import { VersionBanner, VersionsPage, setHashKey, useStoryvidNav } from '../../overrides/VersionsPage';",
    },
    {
      find: "  const [activeView, setActiveView] = useState<'gallery' | 'workspace'>('gallery');",
      replace:
        "  const [activeView, setActiveView] = useState<'gallery' | 'workspace'>('gallery');\n" +
        '  const [versionsFor, setVersionsFor] = useState<string | null>(null);',
    },
    {
      find: '  return (\n    <div className="min-h-screen bg-[#FAFAF8] text-[#18181B] flex flex-col">',
      replace: `  const showVersionsPage = (projectId: string) => {
    setVersionsFor(projectId);
    window.scrollTo({ top: 0, behavior: 'smooth' });
  };
  const closeVersionsPage = () => {
    setVersionsFor(null);
    setHashKey(null);
  };
  const replaceProject = (loaded: StoryProject) => {
    setProjects((prev) => prev.map((p) => (p.id === loaded.id ? loaded : p)));
  };
  useStoryvidNav(projects, showVersionsPage);
  const versionsProject = versionsFor ? projects.find((p) => p.id === versionsFor) : undefined;

  return (
    <div className="min-h-screen bg-[#FAFAF8] text-[#18181B] flex flex-col">`,
    },
    { find: '        activeView={activeView}\n', replace: "        activeView={versionsProject ? 'gallery' : activeView}\n" },
    {
      find: "        onSelectGallery={() => setActiveView('gallery')}\n        onSelectStage={(stage) => {\n",
      replace:
        "        onSelectGallery={() => {\n          closeVersionsPage();\n          setActiveView('gallery');\n        }}\n" +
        '        onSelectStage={(stage) => {\n          closeVersionsPage();\n',
    },
    {
      find: "      {activeView === 'gallery' ? (\n        <PilotGallery",
      replace: `      {versionsProject ? (
        <VersionsPage
          project={versionsProject}
          onReplace={replaceProject}
          onBack={() => {
            closeVersionsPage();
            setActiveView('gallery');
          }}
          onOpen={(loaded, stage) => {
            replaceProject(loaded);
            closeVersionsPage();
            handleOpenProject(loaded.id, stage ?? 'story');
          }}
        />
      ) : activeView === 'gallery' ? (
        <PilotGallery`,
    },
    {
      find: "          onOpenProject={(id) => handleOpenProject(id, 'story')}\n",
      replace: "          onOpenProject={(id) => showVersionsPage(id)}\n          onOpenActive={(id) => handleOpenProject(id, 'story')}\n",
    },
    {
      find: "            {activeStage === 'auto' && (",
      replace:
        '            <VersionBanner\n              project={activeProject}\n              onReplace={replaceProject}\n' +
        '              onShowVersions={() => showVersionsPage(activeProject.id)}\n            />\n\n' +
        "            {activeStage === 'auto' && (",
    },
  ],
  // Tailwind generates only the classes it finds in the files it scans: add overrides/ (the Google Cloud panel, the
  // versions page), which is outside upstream's tree.
  'src/index.css': [{ find: '@import "tailwindcss";', replace: '@import "tailwindcss";\n@source "../../overrides";' }],
  // Drive is off on this site (overrides/googleAuth.ts): every change is kept in the film's draft in Google Cloud and
  // Save Version makes a version of it (overrides/projectStorage.ts, docs/STORAGE.md). The rail's Google Drive panel (folder, sign-in, Sync, Browse,
  // Reset pilot template) is replaced by the Google Cloud panel; the upstream block stays in the file but never renders.
  'src/components/PipelineRail.tsx': [
    {
      find: "import { GoogleSignInButton } from './GoogleSignInButton';",
      replace: "import { GoogleSignInButton } from './GoogleSignInButton';\nimport { StoragePanel } from '../../../overrides/StoragePanel';",
    },
    {
      find: '      {/* Google Drive Cloud Archive */}\n      <div className="space-y-2.5 pt-4 border-t border-[#E4E1DA]">',
      replace: '      <StoragePanel project={activeProject} />\n      {false && (<div className="space-y-2.5 pt-4 border-t border-[#E4E1DA]">',
    },
    { find: '      </div>\n    </aside>', replace: '      </div>)}\n    </aside>' },
  ],
  // The Screening Room renders the film in the browser; here it can only be downloaded, not staged for a Drive sync.
  // Under the header, the film the pipeline rendered (overrides/PipelineFilm.tsx).
  'src/components/StageScreeningRoom.tsx': [
    {
      find: "import { AudioLocaleSwitcher } from './AudioLocaleSwitcher';",
      replace: "import { AudioLocaleSwitcher } from './AudioLocaleSwitcher';\nimport { PipelineFilm } from '../../../overrides/PipelineFilm';",
    },
    {
      find: '      {/* Picture-locked Audio Track / Language Dub Switcher */}',
      replace: '      <PipelineFilm project={project} />\n\n      {/* Picture-locked Audio Track / Language Dub Switcher */}',
    },
    {
      find: 'and stage `.mp4` or `.webm` masters for Google Drive Sync.',
      replace: 'and render `.mp4` or `.webm` masters in your browser to download, or download the film the pipeline rendered.',
    },
    { find: 'Stage Film for Drive (.{exportFormat})', replace: 'Render Film (.{exportFormat})' },
    { find: 'Cancel Staging ({exportPercent}%)', replace: 'Cancel Render ({exportPercent}%)' },
    { find: 'setExportLabel(`Staging ${fileName} for Google Drive sync (06_renders/)...`);', replace: 'setExportLabel(`Finishing ${fileName}...`);' },
    {
      find: '`Staged 06_renders/${fileName} (${(blob.size / (1024 * 1024)).toFixed(1)} MB) — click Sync in the left rail to upload to Google Drive.`',
      replace: '`Rendered ${fileName} (${(blob.size / (1024 * 1024)).toFixed(1)} MB) in this browser: Download saves a copy. It is not stored.`',
    },
  ],
};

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

// extraOverrides: more modules to swap (the studio swaps apiClient.ts). html is no longer used (upstream's index.html
// is served as it is).
export function paperwingHosted(opts: { extraOverrides?: Record<string, string>; html?: boolean } = {}): Plugin {
  const overrides = { ...OVERRIDES, ...(opts.extraOverrides ?? {}) };
  return {
    name: 'paperwing-hosted',
    enforce: 'pre',
    resolveId(source, importer) {
      if (!importer || !source.startsWith('.') || importer.startsWith(overridesDir)) return null;
      const base = path.resolve(path.dirname(importer.split('?')[0]), source);
      for (const ext of ['', '.ts', '.tsx']) {
        const r = rel(base + ext);
        if (r && overrides[r]) return path.join(overridesDir, overrides[r]);
      }
      return null;
    },
    transform(code, id) {
      const r = rel(id);
      return r && PATCHES[r] ? { code: applyPatches(code, PATCHES[r], r), map: null } : null;
    },
  };
}
