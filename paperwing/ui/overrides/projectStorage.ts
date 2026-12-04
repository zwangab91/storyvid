// Wraps upstream src/utils/projectStorage.ts. Projects come from the repository (see pilotStories.ts), so the copy
// the browser keeps in IndexedDB is neither read nor written; rendered films still use IndexedDB as upstream does.
import type { StoryProject } from '../upstream/src/types/studio';

export * from '../upstream/src/utils/projectStorage';

export async function loadSavedProjects(): Promise<StoryProject[]> {
  return [];
}

export async function saveProjectToDb(_project: StoryProject): Promise<void> {
  // Read-only for now: changes stay in this tab.
}
