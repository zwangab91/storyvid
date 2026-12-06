// How the Storage panel's Versions button (StoragePanel.tsx, inside Paperwing's rail) reaches App.tsx, which shows the
// versions page (VersionsPage.tsx; App.tsx is patched in plugin.ts to listen): a window event, so no upstream props
// change. The page's address is #versions=<film key>, so a reload or a link (the API's historyUrl) opens it again.
export const VERSIONS_EVENT = 'storyvid:versions';

export function showVersions(projectId: string) {
  window.dispatchEvent(new CustomEvent<string>(VERSIONS_EVENT, { detail: projectId }));
}

export function hashKey(): string | null {
  const m = /^#versions=(.+)$/.exec(window.location.hash);
  if (!m) return null;
  try {
    return decodeURIComponent(m[1]);
  } catch {
    return null;
  }
}

/** Show (key) or clear (null) the versions page's address without adding a history entry, as Paperwing adds none. */
export function setHashKey(key: string | null) {
  const url = new URL(window.location.href);
  url.hash = key ? `versions=${encodeURIComponent(key)}` : '';
  if (url.href !== window.location.href) window.history.replaceState(window.history.state, '', key ? url.href : url.pathname + url.search);
}
