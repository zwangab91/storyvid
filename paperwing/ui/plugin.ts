// The build of Paperwing Studio's own screens for the site at /paperwing/ (vite.config.ts). What differs from upstream
// is here and in overrides/, so upstream/ can be re-synced as it is:
//   1. A few modules are swapped: where projects come from (Google Cloud, through the site's API), project storage
//      (every change kept in the film's draft in Google Cloud), Google Drive (overrides/cloudArchive.ts: the bucket
//      through the site's API) and Google sign-in (overrides/googleAuth.ts: the studio's own sign-in).
//   2. A few screens are patched: Paperwing's own Drive panel, Drive Library and Sync dialog stay as they are, with
//      "Google Cloud" for "Google Drive" and words that say what the bucket does; the Library is one list of every
//      story, and opening a story goes to its versions page (overrides/VersionsPage.tsx) first; a banner over the
//      pipeline says when what is on screen is read-only (and changes to it are not made) or a change was not saved.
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
  'src/utils/googleDriveArchive.ts': 'cloudArchive.ts',
  // Auto Produce: a run of the film on Cloud Run, followed here (overrides/cloudAutoProduce.ts)
  'src/utils/autoPipelineRunner.ts': 'cloudAutoProduce.ts',
};

type Patch = { find: string; replace: string; times?: number };
const PATCHES: Record<string, Patch[]> = {
  // One list of every story (Paperwing's pilots first, then the studio's other films), no "Custom Stories" section and
  // so no Delete: films are never deleted (CLAUDE.md). A story's card opens its versions page; the hero's "Open Active
  // Pipeline" still opens the pipeline straight away (onOpenActive). A card's cover plays its film as a YouTube
  // thumbnail does (overrides/FilmThumb.tsx: rest on it for a muted preview, click to watch), in place of Paperwing's
  // Preview button; a story with no rendered film opens its Screening Room, as Preview did. The cover is the story's
  // first keyframe (storyCover), so it shows the characters the film has (the owner's choice): a pilot's own cover is
  // Paperwing's bundled art, drawn before the film's characters were.
  'src/components/PilotGallery.tsx': [
    {
      find: "import { ArrowRight, Film, Plus, Trash2 } from 'lucide-react';",
      replace: "import { ArrowRight, Plus, Trash2 } from 'lucide-react';\nimport { FilmThumb, storyCover } from '../../../overrides/FilmThumb';",
    },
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
      find:
        '                <div className="relative aspect-video w-full overflow-hidden bg-[#F2F0EB] border-b border-[#E4E1DA]">\n' +
        '                  <img\n' +
        '                    src={pilot.coverImage}\n' +
        '                    alt={`${pilot.title} tissue-paper collage artwork`}\n' +
        '                    referrerPolicy="no-referrer"\n' +
        '                    className="h-full w-full object-cover transition-transform duration-300 group-hover:scale-[1.02]"\n' +
        '                  />\n' +
        '                </div>\n',
      replace:
        '                <FilmThumb\n' +
        '                  project={pilot}\n' +
        '                  cover={storyCover(pilot)}\n' +
        '                  alt={`${pilot.title} tissue-paper collage artwork`}\n' +
        '                  onNoFilm={() => onOpenScreening(pilot.id)}\n' +
        '                  onOpenPipeline={() => onOpenProject(pilot.id)}\n' +
        '                />\n',
    },
    {
      find:
        '                      <button\n' +
        '                        type="button"\n' +
        '                        onClick={() => onOpenScreening(pilot.id)}\n' +
        '                        className="inline-flex items-center gap-1.5 rounded-lg border border-[#E4E1DA] px-3 py-1.5 text-xs font-medium text-[#18181B] transition-colors hover:bg-[#F2F0EB] whitespace-nowrap shrink-0 cursor-pointer"\n' +
        '                      >\n' +
        '                        <Film className="h-3.5 w-3.5" />\n' +
        '                        Preview\n' +
        '                      </button>\n',
      replace: '',
    },
  ],
  // The versions page between the Library and the pipeline, the banner over the pipeline, and #versions=<key>
  // addresses (overrides/VersionsPage.tsx, overrides/nav.ts).
  'src/App.tsx': [
    // Auto Produce is a run of the film on Cloud Run (overrides/cloudAutoProduce.ts). Stop stops that run (asked
    // first); a run going when the film is opened (started in another tab, before a reload, or from a Claude session)
    // is followed; and a Generate's files go into the film on screen (overrides/cloudService.ts).
    {
      find: '  const handleStopAutoPipeline = () => {\n    autoAbortRef.current?.abort();\n  };',
      replace: '  const handleStopAutoPipeline = () => {\n    void stopCloudRun(autoRunState?.projectId);\n  };',
    },
    {
      find:
        '  const handleUpdateActiveProject = (updater: (prev: StoryProject) => StoryProject) => {\n' +
        '    updateProjectById(activeProject.id, updater);\n  };\n',
      replace:
        '  const handleUpdateActiveProject = (updater: (prev: StoryProject) => StoryProject) => {\n' +
        '    updateProjectById(activeProject.id, updater);\n  };\n' +
        '  useEffect(() => setActiveStory(activeProject), [activeProject]);\n' +
        '  const activeFilmKey = (activeProject as StoryvidProject | undefined)?.storyvidStorage?.key;\n' +
        '  useEffect(() => {\n' +
        "    if (!activeFilmKey || activeView !== 'workspace' || cloudFollowing()) return;\n" +
        '    const id = activeProject.id;\n' +
        '    const controller = new AbortController();\n' +
        '    void attachCloudRun({\n' +
        '      project: activeProject,\n' +
        '      signal: controller.signal,\n' +
        '      updateProject: (updater) => updateProjectById(id, updater),\n' +
        '      onProgress: (next) => setAutoRunState(next),\n' +
        '    });\n' +
        '    return () => {\n' +
        '      if (!cloudFollowing(id)) controller.abort();\n' +
        '    };\n' +
        '    // eslint-disable-next-line react-hooks/exhaustive-deps\n' +
        '  }, [activeFilmKey, activeView]);\n',
    },
    {
      find: "import { createInitialPilotProjects } from './data/pilotStories';",
      replace:
        "import { createInitialPilotProjects } from './data/pilotStories';\n" +
        "import { freshLinks, relink, useFreshStories } from '../../overrides/pilotStories';\n" +
        "import { VersionBanner, VersionsPage, loadVersion, setHashKey, useStoryvidNav } from '../../overrides/VersionsPage';\n" +
        "import { cloudHasUnsyncedEdits, cloudRailState, setBrowseStory } from '../../overrides/cloudArchive';\n" +
        "import { attachCloudRun, cloudFollowing, setProjectReplacer, stopCloudRun } from '../../overrides/cloudAutoProduce';\n" +
        "import { setActiveStory } from '../../overrides/cloudService';\n" +
        "import { FixBudgetBar } from '../../overrides/CloudRuns';\n" +
        'import {\n  adoptProject,\n  blockReadOnlyEdit,\n  discardDraft,\n  getSaveState,\n  hasUnsavedWork,\n  isQuiet,\n' +
        '  isVisit,\n  onStorageChange,\n  restoreHome,\n  useSaveStates,\n  type StoryvidProject,\n' +
        "} from '../../overrides/projectStorage';",
    },
    {
      find: "  const [activeView, setActiveView] = useState<'gallery' | 'workspace'>('gallery');",
      replace:
        "  const [activeView, setActiveView] = useState<'gallery' | 'workspace'>('gallery');\n" +
        '  const [versionsFor, setVersionsFor] = useState<string | null>(null);\n' +
        '  useSaveStates(); // the Google Cloud panel follows each story\'s draft (Unsynced edits)',
    },
    {
      // A saved version, an experiment, or any story for a visitor with the view password is read-only: a change to it
      // is not made (so the screens' inputs stay as they are), and the banner says why (overrides/projectStorage.ts).
      find:
        '  const updateProjectById = (\n    projectId: string,\n    updater: (prev: StoryProject) => StoryProject\n  ) => {\n' +
        '    setProjects((prevList) =>\n      prevList.map((proj) => {\n        if (proj.id !== projectId) return proj;\n' +
        '        const updated = updater(proj);\n',
      replace:
        '  const updateProjectById = (\n    projectId: string,\n    updater: (prev: StoryProject) => StoryProject\n  ) => {\n' +
        '    setProjects((prevList) =>\n      prevList.map((proj) => {\n        if (proj.id !== projectId) return proj;\n' +
        '        const updated = updater(proj);\n' +
        '        if (blockReadOnlyEdit(proj, updated)) return proj;\n',
    },
    {
      find: '  return (\n    <div className="min-h-screen bg-[#FAFAF8] text-[#18181B] flex flex-col">',
      replace: `  // The Library and the versions page show each story as its film (its draft, or its latest version), also while an
  // older version or an experiment is on screen under the story's id (a visit: overrides/projectStorage.ts isVisit).
  // Going back to the Library or to the versions page puts the film back on screen (backHome).
  const homesRef = useRef<Record<string, StoryProject>>({});
  for (const p of projects) if (!isVisit(p)) homesRef.current[p.id] = p;
  const library = projects.map((p) => (isVisit(p) ? (homesRef.current[p.id] ?? p) : p));
  const backHome = (projectId?: string) => {
    for (const p of projectsRef.current) {
      if ((projectId && p.id !== projectId) || !isVisit(p)) continue;
      const home = homesRef.current[p.id];
      if (!home) continue;
      if (!restoreHome(p.id)) adoptProject(home as StoryvidProject);
      setProjects((prev) => prev.map((x) => (x.id === home.id && isVisit(x) ? home : x)));
    }
  };
  const showVersionsPage = (projectId: string) => {
    backHome(projectId);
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
  // A run's progress, then the version it saved, take a story's place on screen (overrides/cloudAutoProduce.ts).
  useEffect(() => {
    setProjectReplacer((id, fn) => setProjects((prev) => prev.map((p) => (p.id === id ? fn(p) : p))));
    return () => setProjectReplacer(null);
  }, []);
  // A story's first change makes it a film (projectStorage.ts): from then on the screens show it as that film.
  useEffect(
    () =>
      onStorageChange((id, patch) => {
        const home = homesRef.current[id];
        if (home) homesRef.current[id] = { ...home, ...patch };
        setProjects((prev) => prev.map((p) => (p.id === id && !isVisit(p) ? { ...p, ...patch } : p)));
      }),
    []
  );
  // Signed links last 6 to 12 hours: a few hours on, the stories are fetched again (overrides/pilotStories.ts). A
  // story with nothing waiting to be saved is taken whole; elsewhere only the links change, so no change is lost.
  useFreshStories((fresh) => {
    const links = freshLinks(fresh);
    const take = new Map<string, StoryProject>();
    for (const f of fresh) {
      const cur = projectsRef.current.find((p) => p.id === f.id);
      if (cur && !isVisit(cur) && isQuiet(f.id)) take.set(f.id, f);
    }
    for (const id of Object.keys(homesRef.current)) homesRef.current[id] = take.get(id) ?? relink(homesRef.current[id], links);
    for (const f of take.values()) adoptProject(f as StoryvidProject);
    setProjects((prev) => prev.map((p) => (take.has(p.id) && !isVisit(p) ? take.get(p.id)! : relink(p, links))));
  });
  // The rail's "Discard unsynced edits" (where Paperwing has "Reset pilot template"): drop the film's draft (and a
  // change that was not kept), or a destination folder other than the film's own, and show the film as its latest
  // version.
  const handleDiscardCloudEdits = async (projectId: string) => {
    const p = projectsRef.current.find((x) => x.id === projectId) as StoryvidProject | undefined;
    const s = p?.storyvidStorage;
    const live = getSaveState(projectId);
    const key = live?.key ?? s?.key;
    if (!p || !key) return;
    const draft = Boolean(live?.draft ?? s?.draft);
    const notKept = live?.status === 'error' || hasUnsavedWork(projectId);
    const film = key.replace(/^exp~/, '');
    const ok = window.confirm(
      draft || notKept
        ? \`Discard the unsynced edits? \${film} stays as version \${live?.latest ?? s?.latest}.\`
        : \`Set the destination folder back to \${film}?\`
    );
    if (!ok) return;
    try {
      if (draft || notKept) await discardDraft(projectId);
      replaceProject(await loadVersion(key, null, projectId));
      setDriveSyncByProject((prev) => {
        const next = { ...prev };
        delete next[projectId];
        return next;
      });
    } catch (err) {
      setDriveSyncByProject((prev) => ({
        ...prev,
        [projectId]: { ...prev[projectId], status: 'error', message: err instanceof Error ? err.message : String(err) },
      }));
    }
  };
  useStoryvidNav(library, showVersionsPage);
  const versionsProject = versionsFor ? library.find((p) => p.id === versionsFor) : undefined;

  return (
    <div className="min-h-screen bg-[#FAFAF8] text-[#18181B] flex flex-col">`,
    },
    { find: '        activeView={activeView}\n', replace: "        activeView={versionsProject ? 'gallery' : activeView}\n" },
    {
      // the Library shows each film, not a version or experiment that was on screen; a tab of the top bar opens the
      // story whose versions page is showing
      find: "        onSelectGallery={() => setActiveView('gallery')}\n        onSelectStage={(stage) => {\n",
      replace:
        "        onSelectGallery={() => {\n          closeVersionsPage();\n          backHome();\n          setActiveView('gallery');\n        }}\n" +
        '        onSelectStage={(stage) => {\n          if (versionsFor) setActiveProjectId(versionsFor);\n          closeVersionsPage();\n',
    },
    {
      find: "      {activeView === 'gallery' ? (\n        <PilotGallery",
      replace: `      {versionsProject ? (
        <VersionsPage
          project={versionsProject}
          onReplace={replaceProject}
          onBack={() => {
            closeVersionsPage();
            backHome();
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
    { find: '        <PilotGallery\n          projects={projects}\n', replace: '        <PilotGallery\n          projects={library}\n' },
    {
      find: "          onOpenProject={(id) => handleOpenProject(id, 'story')}\n",
      replace: "          onOpenProject={(id) => showVersionsPage(id)}\n          onOpenActive={(id) => handleOpenProject(id, 'story')}\n",
    },
    // a change the studio did not keep shows in the panel's status line (overrides/cloudArchive.ts)
    {
      find: '            driveSyncState={driveSyncByProject[activeProject.id]}\n',
      replace: '            driveSyncState={cloudRailState(activeProject, driveSyncByProject[activeProject.id])}\n',
    },
    {
      find: "            {activeStage === 'auto' && (",
      replace:
        '            <VersionBanner\n              project={activeProject}\n              onReplace={replaceProject}\n' +
        '              onShowVersions={() => showVersionsPage(activeProject.id)}\n            />\n' +
        '            <FixBudgetBar project={activeProject} />\n\n' +
        "            {activeStage === 'auto' && (",
    },
    // Paperwing's Drive panel over Google Cloud (overrides/cloudArchive.ts). "Unsynced edits" is the film's draft (or a
    // destination folder other than its own), not Paperwing's local timestamps. The status line is Paperwing's own:
    // "Synced · <when the version on screen was saved>" (archiveRef.lastSyncedAt), and after a Sync "Synced N files"
    // with Open (the folder just synced, in Cloud Console).
    {
      find: `            hasUnsavedChanges={(() => {
              const ref = getDefaultArchiveRef(activeProject);
              const syncedAt =
                driveSyncByProject[activeProject.id]?.lastSyncedAt ?? ref.lastSyncedAt ?? 0;
              const hasAnyGeneratedMedia =
                Boolean(activeProject.referenceSheetImage) ||
                Boolean(activeProject.characters?.some((c) => Boolean(c.referenceSheetImage))) ||
                activeProject.scenes.some(
                  (s) =>
                    Boolean(s.keyframeImage) ||
                    Boolean(s.videoClipUrl) ||
                    Boolean(s.narrationAudio)
                );
              return syncedAt > 0
                ? activeProject.updatedAt > syncedAt + 1000
                : hasAnyGeneratedMedia;
            })()}`,
      replace: '            hasUnsavedChanges={cloudHasUnsyncedEdits(activeProject)}',
    },
    { find: '            onResetPilot={handleResetPilot}', replace: '            onResetPilot={(id) => void handleDiscardCloudEdits(id)}' },
    {
      // Browse lists the films of the story on screen (cloudArchive.ts), not every story
      find: '            onOpenArchiveModal={() => setIsArchiveModalOpen(true)}',
      replace:
        '            onOpenArchiveModal={() => {\n              setBrowseStory(activeProject);\n' +
        '              setIsArchiveModalOpen(true);\n            }}',
    },
    {
      find: '`https://drive.google.com/drive/folders/${plan.existingProjectFolderId}`',
      replace: 'plan.existingProjectFolderId',
      times: 2,
    },
    { find: 'message || \'Google Drive session expired. Please sign in with Google again.\'', replace: "message || 'Your studio session ended. Sign in again.'" },
    { find: "setDriveActionProgress('Working on Google Drive...');", replace: "setDriveActionProgress('Working on Google Cloud...');" },
    { find: "'Google Drive action failed.'", replace: "'Google Cloud action failed.'" },
    { find: "'Failed to inspect Google Drive archive.'", replace: "'Failed to inspect the Google Cloud folder.'" },
    {
      find: 'message: `Google Drive folder "${plan.archiveKey}" is locked as Golden Master.',
      replace: 'message: `Google Cloud folder "${plan.archiveKey}" is locked as Golden Master.',
    },
    {
      find: '? ` · ${plan.renderNotices.length} film(s) not staged in Stage 05`',
      replace: "? ` · ${plan.renderNotices.length} note(s): Sync to read them`",
    },
    {
      find: "? ' (previous takes backed up to _history/ first)'",
      replace: "? ' (earlier takes stay in History)'",
    },
    {
      find: "          title: 'Sync Studio Archive to Google Drive',",
      replace:
        "          title: !plan.copy\n" +
        "            ? 'Sync Studio Archive to Google Cloud'\n" +
        "            : plan.create\n" +
        "              ? 'Save a Copy as a New Film in Google Cloud'\n" +
        "              : 'Sync into Another Film of This Story',",
    },
    {
      find: `            plan.toUpdate.length > 0
              ? 'Review and confirm updating this production archive in your Google Drive.'
              : 'Review and confirm creating this studio production archive inside your Google Drive. All 6 departments (story, lookdev, scenes, audio, subtitles, and renders) will be preserved.',`,
      replace: `            !plan.copy
              ? \`Review and confirm saving these changes as version \${plan.targetVersion + 1} of \${plan.archiveKey} in Google Cloud.\`
              : plan.create
                ? \`Review and confirm saving this story as a new film, \${plan.archiveKey}, in Google Cloud. Its earlier takes and versions stay with the film it came from; from now on the story opens as the new film (Browse loads either).\`
                : \`Review and confirm saving this story as version \${plan.targetVersion + 1} of \${plan.archiveKey} in Google Cloud. From now on the story opens as that film (Browse loads either).\`,`,
    },
    {
      find: "            'Unchanged files are skipped by SHA-256 hash. Whenever an existing keyframe, clip, voice track, render, or manuscript is updated in the same folder, its prior take is copied into a sibling _history/ folder in Drive first (accumulating v001, v002, ...).',",
      replace:
        "            'Unchanged files are skipped by SHA-256 hash. Nothing in Google Cloud is overwritten: each Sync makes the folder\\'s next version, and every earlier version, with each scene\\'s earlier keyframes and clips, stays in History.',",
    },
    {
      find: "          confirmLabel: 'Confirm & Upload to Drive',",
      replace: "          confirmLabel: plan.copy ? 'Confirm & Save Copy' : 'Confirm & Sync to Google Cloud',\n          nameField: true,",
    },
    { find: "progressText: 'Starting Google Drive upload...',", replace: "progressText: 'Starting Google Cloud sync...'," },
    {
      find: 'message: `Synced ${result.createdCount + result.updatedCount} files`,',
      replace: 'message: `Synced ${result.createdCount + result.updatedCount} files as version ${result.version}`,',
    },
    {
      // Load: the status line is the loaded film's, not a message left from an earlier Sync of another folder
      find: `      [loaded.id]: {
        ...prev[loaded.id],
        status: 'synced',
        lastSyncedAt: loaded.archiveRef?.lastSyncedAt || Date.now(),`,
      replace: `      [loaded.id]: {
        status: 'synced',
        lastSyncedAt: loaded.archiveRef?.lastSyncedAt || Date.now(),`,
    },
    {
      // a Sync into another folder: the story is that film from now on
      find: `              if (p.id !== latest.id) return p;
              const next: StoryProject = {
                ...p,
                archiveRef: {
                  ...getDefaultArchiveRef(p),
                  series: result.series,`,
      replace: `              if (p.id !== latest.id) return p;
              const next: StoryProject = {
                ...(result.loaded ?? p),
                archiveRef: {
                  ...getDefaultArchiveRef(result.loaded ?? p),
                  series: result.series,`,
    },
  ],
  // Tailwind generates only the classes it finds in the files it scans: add overrides/ (the versions page, the
  // Screening Room's film strip, the version name field) and this file (classes the patches bring), which are outside
  // upstream's tree.
  'src/index.css': [
    { find: '@import "tailwindcss";', replace: '@import "tailwindcss";\n@source "../../overrides";\n@source "../../plugin.ts";' },
  ],
  // Paperwing's Google Drive panel, over Google Cloud (overrides/cloudArchive.ts, docs/STORAGE.md). The box is the
  // folder Sync writes to: the film's own (Sync makes its next version) or a new Story Folder name (Sync saves a copy
  // there as a new film). The Series Folder is always films/: experiments are on the versions page. "Reset pilot
  // template" becomes "Discard unsynced edits" (a pilot here is a film in Google Cloud, not Paperwing's bundled copy).
  'src/components/PipelineRail.tsx': [
    // No story selector (the owner's choice): stories are chosen in the Library (Pilot Stories), through their versions
    // page; the rail names the story on screen.
    {
      find:
        '        <label\n' +
        '          htmlFor="active-story-select"\n' +
        '          className="block text-xs font-medium text-[#57534E]"\n' +
        '        >\n' +
        '          Active Story\n' +
        '        </label>\n' +
        '        <div className="relative">\n' +
        '          <select\n' +
        '            id="active-story-select"\n' +
        '            value={activeProject.id}\n' +
        '            onChange={(e) => onSelectProject(e.target.value)}\n' +
        '            className="w-full appearance-none rounded-lg border border-[#E4E1DA] bg-white py-2.5 pl-3 pr-9 text-sm font-medium text-[#18181B] focus:border-[#18181B] focus:outline-none cursor-pointer"\n' +
        '          >\n' +
        '            <optgroup label="Pilot Benchmark Stories">\n' +
        '              {projects\n' +
        '                .filter((p) => p.isPilot)\n' +
        '                .map((p) => (\n' +
        '                  <option key={p.id} value={p.id}>\n' +
        '                    {p.nativeTitle === p.title ? p.title : `${p.nativeTitle} (${p.title})`}\n' +
        '                  </option>\n' +
        '                ))}\n' +
        '            </optgroup>\n' +
        '            {projects.some((p) => !p.isPilot) && (\n' +
        '              <optgroup label="Custom Stories">\n' +
        '                {projects\n' +
        '                  .filter((p) => !p.isPilot)\n' +
        '                  .map((p) => (\n' +
        '                    <option key={p.id} value={p.id}>\n' +
        '                      {p.nativeTitle}\n' +
        '                    </option>\n' +
        '                  ))}\n' +
        '              </optgroup>\n' +
        '            )}\n' +
        '          </select>\n' +
        '          <ChevronDown className="pointer-events-none absolute right-2.5 top-1/2 h-4 w-4 -translate-y-1/2 text-[#57534E]" />\n' +
        '        </div>\n',
      replace:
        '        <p className="block text-xs font-medium text-[#57534E]">Active Story</p>\n' +
        '        <p className="text-sm font-medium text-[#18181B]">\n' +
        '          {activeProject.nativeTitle === activeProject.title\n' +
        '            ? activeProject.title\n' +
        '            : `${activeProject.nativeTitle} (${activeProject.title})`}\n' +
        '        </p>\n',
    },
    {
      find: '<span className="text-xs font-medium text-[#57534E]">Google Drive</span>',
      replace: '<span className="text-xs font-medium text-[#57534E]">Google Cloud</span>',
    },
    // A read-only version, experiment or latest-with-a-draft on screen: Sync would save something else (the draft, or
    // the latest version), so Sync and the folder editor are off, with why (overrides/cloudArchive.ts).
    {
      find: "import { GoogleSignInButton } from './GoogleSignInButton';",
      replace:
        "import { GoogleSignInButton } from './GoogleSignInButton';\n" +
        "import { cloudReadOnlyHint, cloudSyncedLabel } from '../../../overrides/cloudArchive';",
    },
    {
      find: '  const lastDriveSyncAt = driveSyncState?.lastSyncedAt || archiveRef.lastSyncedAt;\n',
      replace:
        '  const lastDriveSyncAt = driveSyncState?.lastSyncedAt || archiveRef.lastSyncedAt;\n' +
        '  const readOnlyHint = cloudReadOnlyHint(activeProject);\n' +
        '  const syncedLabel = cloudSyncedLabel(activeProject, lastDriveSyncAt);\n',
    },
    {
      find: '            type="button"\n            disabled={isDriveBusy}\n            onClick={() => setIsEditingFolder(true)}\n',
      replace: '            type="button"\n            disabled={isDriveBusy || Boolean(readOnlyHint)}\n            onClick={() => setIsEditingFolder(true)}\n',
    },
    {
      find: 'title="Edit Google Drive destination folder for this story"',
      replace:
        "title={readOnlyHint ?? 'Edit the Google Cloud folder for this story: a new Story Folder name saves a copy there as a new film'}",
    },
    {
      find: '                type="button"\n                disabled={isDriveBusy}\n                onClick={() => onSyncToDrive?.()}\n',
      replace: '                type="button"\n                disabled={isDriveBusy || Boolean(readOnlyHint)}\n                onClick={() => onSyncToDrive?.()}\n',
    },
    {
      find: '            {isDriveBusy && driveSyncState?.progressText && (\n',
      replace:
        '            {readOnlyHint && !isDriveBusy && (\n' +
        '              <p className="text-[11px] text-[#57534E] leading-snug">{readOnlyHint}</p>\n' +
        '            )}\n\n' +
        '            {isDriveBusy && driveSyncState?.progressText && (\n',
    },
    // The status line's time is when the version on screen was saved (by Sync, Save Version, a run or a restore): it
    // names the version, with the date when it is not today.
    {
      find:
        '                  <span className="text-[#2B7A4B] truncate">\n' +
        '                    {driveSyncState?.message ||\n' +
        "                      (lastDriveSyncAt ? `Synced · ${formatSyncTime(lastDriveSyncAt)}` : 'Synced')}\n",
      replace:
        '                  <span className="text-[#2B7A4B] truncate" title={driveSyncState?.message || syncedLabel.title}>\n' +
        '                    {driveSyncState?.message || syncedLabel.text}\n',
    },
    { find: 'My Drive / Paperwing Studio /', replace: 'Cloud Storage / Paperwing /', times: 2 },
    {
      find: '                  id="rail-drive-series"\n                  type="text"\n',
      replace:
        '                  id="rail-drive-series"\n                  type="text"\n                  disabled\n' +
        '                  title="Films are kept in films/. Experiments are on the story\'s versions page."\n',
    },
    {
      find: 'Sign in to sync or browse your cloud archives in Google Drive.',
      replace: 'Sign in with the studio password to sync or browse the films in Google Cloud.',
    },
    {
      find: 'title="Unchanged files are skipped by SHA-256 hash. Whenever an existing keyframe, clip, voice track, render, or manuscript is updated in the same folder, its prior take is copied into a sibling _history/ folder in Drive first (accumulating v001, v002, ...)."',
      replace:
        'title={readOnlyHint ?? "Unchanged files are skipped by SHA-256 hash. Sync makes the folder\'s next version in Google Cloud; every earlier version, with each scene\'s earlier keyframes and clips, stays in History."}',
    },
    {
      find: 'title="Browse Google Drive library: load saved projects, open folders, inspect/restore _history/, or lock Golden Masters"',
      replace:
        'title="Browse the Google Cloud library: load saved films, open their folders, inspect or restore earlier takes, or lock Golden Masters"',
    },
    {
      find: '        {activeProject.isPilot && (\n          <button\n            type="button"\n            onClick={() => onResetPilot(activeProject.id)}',
      replace:
        '        {hasUnsavedChanges && !isDriveBusy && isGoogleConnected && (\n          <button\n            type="button"\n            onClick={() => onResetPilot(activeProject.id)}',
    },
    { find: '            Reset pilot template', replace: '            Discard unsynced edits' },
  ],
  // Paperwing's Drive Library, over Google Cloud: every film with its folder in Cloud Console, History (each scene's
  // earlier keyframes and clips, from earlier versions), Restore (a new version with that take back), Lock as Golden
  // Master, and Load (the story opens as that film).
  'src/components/ArchiveBrowserModal.tsx': [
    { find: 'My Drive / Paperwing Studio', replace: 'Cloud Storage / Paperwing', times: 6 },
    // one step wider, so a film's row keeps its path and title on one line next to the longer "Google Cloud" buttons
    {
      find: 'className="flex max-h-[90vh] w-full max-w-3xl flex-col rounded-2xl',
      replace: 'className="flex max-h-[90vh] w-full max-w-5xl flex-col rounded-2xl',
    },
    { find: '              Google Drive Library', replace: '              Google Cloud Library' },
    { find: 'aria-label="Close Google Drive library"', replace: 'aria-label="Close Google Cloud library"' },
    { find: "'Failed to list Google Drive archives.'", replace: "'Failed to list the films in Google Cloud.'" },
    { find: "'Failed to load project from Google Drive.'", replace: "'Failed to load the film from Google Cloud.'" },
    { find: "'Failed to load Google Drive history.'", replace: "'Failed to load the film\\'s earlier takes.'" },
    { find: "? 'Lock Google Drive Archive as Golden Master?'", replace: "? 'Lock Google Cloud Archive as Golden Master?'" },
    { find: ": 'Unlock Google Drive Archive?'", replace: ": 'Unlock Google Cloud Archive?'" },
    {
      find: "? 'This updates project_manifest.json in Google Drive to mark this folder read-only, preventing future accidental overwrites.'",
      replace:
        "? 'This marks the folder read-only in Google Cloud: Sync, Restore and Promote into it are refused until it is unlocked. Pipeline runs still save their versions.'",
    },
    {
      find: ": 'This updates project_manifest.json in Google Drive so future syncs can update files in this folder.'",
      replace: ": 'This lets Sync and Restore make new versions of this folder again.'",
    },
    { find: '`File updated: project_manifest.json`', replace: '`Lock kept in: renders/locks/${arc.series}/${arc.project}.json`' },
    { find: "confirmLabel: nextLocked ? 'Lock in Drive' : 'Unlock in Drive',", replace: "confirmLabel: nextLocked ? 'Lock in Google Cloud' : 'Unlock in Google Cloud'," },
    { find: '${arc.archiveKey} in Google Drive.`', replace: '${arc.archiveKey} in Google Cloud.`', times: 2 },
    { find: 'title: `Restore ${take.version} in Google Drive?`', replace: 'title: `Restore ${take.version} in Google Cloud?`' },
    {
      find: 'description: `This will replace the active "${take.fileName}" in Google Drive with archived take ${take.version}. Before overwriting, the current active file will automatically be copied into _history/.`',
      replace:
        'description: `This makes a new version of ${arc.archiveKey} with take ${take.version} of "${take.fileName}" back in its scene. The take it replaces stays in History, as does every earlier version.`',
    },
    { find: "confirmLabel: 'Confirm & Restore in Drive',", replace: "confirmLabel: 'Confirm & Restore in Google Cloud'," },
    {
      find: '`Restored ${take.version} of ${take.fileName} in Google Drive (previous active take saved to _history/).`',
      replace: '`Restored ${take.version} of ${take.fileName}: a new version of ${arc.archiveKey} in Google Cloud. Load it to open it here.`',
    },
    {
      find: "Sign in with Google to load saved productions, inspect Drive{' '}\n                    <span className=\"font-mono text-[#18181B]\">_history/</span> takes, or lock Golden Masters.",
      replace:
        "Sign in with the studio password to load saved films, inspect earlier{' '}\n                    <span className=\"font-mono text-[#18181B]\">History</span> takes, or lock Golden Masters.",
    },
    { find: 'No productions saved in Google Drive yet.', replace: 'This story has no film in Google Cloud yet.' },
    { find: '                            Open in Drive', replace: '                            Open in Google Cloud' },
    { find: "? 'Unlock Golden Master in Google Drive'", replace: "? 'Unlock Golden Master in Google Cloud'" },
    { find: ": 'Lock as Golden Master in Google Drive'", replace: ": 'Lock as Golden Master in Google Cloud'" },
    { find: "? 'Unlock Google Drive archive'", replace: "? 'Unlock Google Cloud archive'" },
    { find: ": 'Lock Google Drive archive'", replace: ": 'Lock Google Cloud archive'" },
    { find: "{isLoadingThis ? 'Downloading...' : 'Load from Drive'}", replace: "{isLoadingThis ? 'Opening...' : 'Load from Google Cloud'}" },
    { find: 'Drive _history/ Takes ({takes.length})', replace: 'Earlier Takes ({takes.length})' },
    {
      find: 'No archived previous takes in this Drive folder yet.',
      replace: 'No earlier takes yet: when a version replaces a keyframe or clip, the one it replaced is listed here.',
    },
  ],
  // Paperwing's confirm dialog, with an optional version name for a Sync (overrides/VersionNameField.tsx).
  'src/components/DriveConfirmModal.tsx': [
    {
      find: "import { AlertTriangle, CloudUpload, Loader2, X } from 'lucide-react';",
      replace:
        "import { AlertTriangle, CloudUpload, Loader2, X } from 'lucide-react';\n" +
        "import { VersionNameField } from '../../../overrides/VersionNameField';",
    },
    { find: '  tone?: \'primary\' | \'caution\';\n}', replace: '  tone?: \'primary\' | \'caution\';\n  nameField?: boolean; // Sync: name the version it makes\n}' },
    { find: 'aria-label="Cancel Google Drive action"', replace: 'aria-label="Cancel Google Cloud action"' },
    { find: "{progressText || 'Updating Google Drive...'}", replace: "{progressText || 'Updating Google Cloud...'}" },
    { find: 'Render Archive Notes (06_renders/)', replace: 'Notes' },
    {
      find: '          {isRunning && (\n            <div className="flex items-center gap-2 rounded-lg',
      replace:
        '          {request.nameField && <VersionNameField disabled={isRunning} />}\n\n' +
        '          {isRunning && (\n            <div className="flex items-center gap-2 rounded-lg',
    },
  ],
  // The studio's own sign-in (overrides/googleAuth.ts) stands for Google sign-in, so the button does not say Google.
  'src/components/GoogleSignInButton.tsx': [
    { find: "import { Loader2 } from 'lucide-react';", replace: "import { Loader2, LogIn } from 'lucide-react';" },
    { find: "  label = 'Sign in with Google',", replace: "  label = 'Sign in to the studio'," },
    {
      find: '      ) : (\n        <svg',
      replace: '      ) : (\n        <LogIn className="h-4 w-4 shrink-0 text-[#57534E]" />\n      )}\n      {false && (\n        <svg',
    },
  ],
  // Every Generate goes to the studio's Gemini service on Cloud Run with a ticket for the film on screen
  // (overrides/cloudService.ts pipelineFetch); the site's own API calls go as they are.
  'src/utils/apiClient.ts': [
    {
      find: "} from '../types/studio';\n\nasync function getJson<T>",
      replace: "} from '../types/studio';\nimport { pipelineFetch } from '../../../overrides/cloudService';\n\nasync function getJson<T>",
    },
    {
      find: 'async function postJson<T>(url: string, body: unknown, signal?: AbortSignal): Promise<T> {\n  const response = await fetch(url, {',
      replace: 'async function postJson<T>(url: string, body: unknown, signal?: AbortSignal): Promise<T> {\n  const response = await pipelineFetch(url, {',
    },
    // the storyboard's Film length (overrides/StoryboardLength.tsx)
    {
      find: '    lockedCharacters?: ExtractedCastCharacter[];\n  },\n  signal?: AbortSignal\n) {\n  return postJson<StoryboardApiResponse>',
      replace:
        "    lockedCharacters?: ExtractedCastCharacter[];\n    beats?: 'story' | 'paperwing' | number;\n  },\n" +
        '  signal?: AbortSignal\n) {\n  return postJson<StoryboardApiResponse>',
    },
  ],
  // Stage 01: Film length beside Generate Storyboard (overrides/StoryboardLength.tsx), from the story text unless
  // Paperwing's 5 to 8 is picked; the storyboard step's `beats` (paperwing/service.py).
  'src/components/StageStoryBeats.tsx': [
    {
      find: "import { useRef, useState } from 'react';\n",
      replace:
        "import { useRef, useState } from 'react';\n" +
        "import { StoryboardLength, type BeatsFrom } from '../../../overrides/StoryboardLength';\n",
    },
    {
      find: '  const [isGenerating, setIsGenerating] = useState(false);\n',
      replace:
        '  const [isGenerating, setIsGenerating] = useState(false);\n' +
        "  const [beatsFrom, setBeatsFrom] = useState<BeatsFrom>('story');\n",
    },
    {
      find: '        lockedCharacters: lockedCharsForPrompt,\n      });\n',
      replace: '        lockedCharacters: lockedCharsForPrompt,\n        beats: beatsFrom,\n      });\n',
    },
    {
      find: '              )}\n            </div>\n            <p className="text-xs text-[#57534E]">\n              {preserveLockedCast',
      replace:
        '              )}\n' +
        '              <StoryboardLength\n' +
        '                sourceText={project.sourceText}\n' +
        '                language={project.language}\n' +
        '                value={beatsFrom}\n' +
        '                onChange={setBeatsFrom}\n' +
        '                disabled={isGenerating}\n' +
        '              />\n' +
        '            </div>\n            <p className="text-xs text-[#57534E]">\n              {preserveLockedCast',
    },
  ],
  // Auto Produce: the run on Cloud Run, its budget and its log (overrides/CloudRuns.tsx).
  'src/components/StageAutoProduce.tsx': [
    {
      find: "import { useEffect, useState } from 'react';\nimport type { StageId, StoryProject } from '../types/studio';",
      replace:
        "import { useEffect, useState } from 'react';\nimport type { StageId, StoryProject } from '../types/studio';\n" +
        "import { CloudRunNote } from '../../../overrides/CloudRuns';",
    },
    {
      find: '      {/* Run Status Banner (Error / Cancelled / Completed) */}',
      replace: '      <CloudRunNote project={project} />\n\n      {/* Run Status Banner (Error / Cancelled / Completed) */}',
    },
  ],
  // The Screening Room: under the header, the film the pipeline rendered (overrides/PipelineFilm.tsx) and a render
  // running on Cloud Run (overrides/CloudRuns.tsx). .mp4 is rendered on Cloud Run, as a pipeline run renders it, and
  // kept with a new version (Paperwing records the film in the browser and has its own server convert the recording,
  // /api/export/mp4/*, which this site does not have); .webm is still recorded in the browser, to download.
  'src/components/StageScreeningRoom.tsx': [
    {
      find: "import { AudioLocaleSwitcher } from './AudioLocaleSwitcher';",
      replace:
        "import { AudioLocaleSwitcher } from './AudioLocaleSwitcher';\nimport { PipelineFilm } from '../../../overrides/PipelineFilm';\n" +
        "import { CloudRenderNote } from '../../../overrides/CloudRuns';\nimport { renderOnCloudRun } from '../../../overrides/cloudAutoProduce';",
    },
    {
      find: '      {/* Picture-locked Audio Track / Language Dub Switcher */}',
      replace:
        '      <PipelineFilm project={project} />\n      <CloudRenderNote project={project} />\n\n' +
        '      {/* Picture-locked Audio Track / Language Dub Switcher */}',
    },
    {
      find: 'and stage `.mp4` or `.webm` masters for Google Drive Sync.',
      replace: 'and render the `.mp4` master on Cloud Run (kept with a new version of the film), or a `.webm` in your browser to download.',
    },
    {
      find: "  const handleExportFilm = async (format: 'mp4' | 'webm' = exportFormat) => {\n    setIsPlaying(false);\n",
      replace:
        "  const handleExportFilm = async (format: 'mp4' | 'webm' = exportFormat) => {\n    setIsPlaying(false);\n" +
        "    if (format === 'mp4') {\n      void renderOnCloudRun(project, onUpdateProject);\n      return;\n    }\n",
    },
    { find: 'cursor-pointer disabled:opacity-55 ${', replace: 'cursor-pointer disabled:opacity-55 disabled:cursor-not-allowed ${' },
    {
      find: 'Stage Film for Drive (.{exportFormat})',
      replace: "{exportFormat === 'mp4' ? 'Render Film on Cloud Run (.mp4)' : 'Render Film (.webm)'}",
    },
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

export function paperwingHosted(): Plugin {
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
  };
}
