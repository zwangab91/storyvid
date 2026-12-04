import type { StoryLanguage, StoryProject } from '../types/studio';

const DB_NAME = 'paperwing-studio-db';
const DB_VERSION = 2;
const STORE_NAME = 'projects';
const RENDERS_STORE_NAME = 'renders';

export interface StoredProjectRender {
  key: string; // `${projectId}::${locale}::${format}`
  projectId: string;
  locale: StoryLanguage;
  format: 'mp4' | 'webm';
  fileName: string; // e.g. master_zh.mp4
  mimeType: string;
  blob: Blob;
  fingerprint: string;
  sizeBytes: number;
  exportedAt: number;
}

export function makeRenderStorageKey(
  projectId: string,
  locale: StoryLanguage,
  format: 'mp4' | 'webm'
): string {
  return `${projectId}::${locale}::${format}`;
}

function openDb(): Promise<IDBDatabase> {
  return new Promise((resolve, reject) => {
    const request = indexedDB.open(DB_NAME, DB_VERSION);
    request.onupgradeneeded = () => {
      const db = request.result;
      if (!db.objectStoreNames.contains(STORE_NAME)) {
        db.createObjectStore(STORE_NAME, { keyPath: 'id' });
      }
      if (!db.objectStoreNames.contains(RENDERS_STORE_NAME)) {
        const renderStore = db.createObjectStore(RENDERS_STORE_NAME, { keyPath: 'key' });
        renderStore.createIndex('byProject', 'projectId', { unique: false });
      }
    };
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error);
  });
}

export async function loadSavedProjects(): Promise<StoryProject[]> {
  try {
    const db = await openDb();
    return await new Promise((resolve, reject) => {
      const tx = db.transaction(STORE_NAME, 'readonly');
      const store = tx.objectStore(STORE_NAME);
      const req = store.getAll();
      req.onsuccess = () => resolve((req.result as StoryProject[]) || []);
      req.onerror = () => reject(req.error);
    });
  } catch {
    return [];
  }
}

export async function saveProjectToDb(project: StoryProject): Promise<void> {
  try {
    const db = await openDb();
    await new Promise<void>((resolve, reject) => {
      const tx = db.transaction(STORE_NAME, 'readwrite');
      const store = tx.objectStore(STORE_NAME);
      store.put(project);
      tx.oncomplete = () => resolve();
      tx.onerror = () => reject(tx.error);
    });
  } catch {
    // Non-fatal persistence failure (e.g., private browsing quota)
  }
}

export async function saveProjectRenderToDb(render: StoredProjectRender): Promise<void> {
  try {
    const db = await openDb();
    await new Promise<void>((resolve, reject) => {
      const tx = db.transaction(RENDERS_STORE_NAME, 'readwrite');
      const store = tx.objectStore(RENDERS_STORE_NAME);
      store.put(render);
      tx.oncomplete = () => resolve();
      tx.onerror = () => reject(tx.error);
    });
  } catch {
    // Non-fatal persistence failure (e.g., storage quota exceeded)
  }
}

export async function loadProjectRendersFromDb(
  projectId: string
): Promise<StoredProjectRender[]> {
  try {
    const db = await openDb();
    return await new Promise((resolve, reject) => {
      const tx = db.transaction(RENDERS_STORE_NAME, 'readonly');
      const store = tx.objectStore(RENDERS_STORE_NAME);
      const idx = store.index('byProject');
      const req = idx.getAll(IDBKeyRange.only(projectId));
      req.onsuccess = () => resolve((req.result as StoredProjectRender[]) || []);
      req.onerror = () => reject(req.error);
    });
  } catch {
    return [];
  }
}

export async function deleteProjectRendersFromDb(projectId: string): Promise<void> {
  try {
    const db = await openDb();
    const existing = await loadProjectRendersFromDb(projectId);
    if (existing.length === 0) return;
    await new Promise<void>((resolve, reject) => {
      const tx = db.transaction(RENDERS_STORE_NAME, 'readwrite');
      const store = tx.objectStore(RENDERS_STORE_NAME);
      for (const item of existing) {
        store.delete(item.key);
      }
      tx.oncomplete = () => resolve();
      tx.onerror = () => reject(tx.error);
    });
  } catch {
    // Ignore cleanup errors
  }
}

export async function deleteProjectFromDb(projectId: string): Promise<void> {
  try {
    const db = await openDb();
    await new Promise<void>((resolve, reject) => {
      const tx = db.transaction(STORE_NAME, 'readwrite');
      const store = tx.objectStore(STORE_NAME);
      store.delete(projectId);
      tx.oncomplete = () => resolve();
      tx.onerror = () => reject(tx.error);
    });
    await deleteProjectRendersFromDb(projectId);
  } catch {
    // Ignore storage cleanup errors
  }
}
