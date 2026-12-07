// Replaces upstream src/utils/googleAuth.ts. Paperwing signs in to Google for Drive; here the films are in the studio's
// Google Cloud bucket (cloudArchive.ts), so the studio's own sign-in stands for it: signed in with the studio password,
// Paperwing's Drive panel and Library show as connected; with the view password, they offer sign-in, which goes back
// to the site's password page. Sign out signs out of the studio.
import type { User } from 'firebase/auth';
import { canEdit } from './pilotStories';

export const SCOPES: string[] = [];

const TOKEN = 'studio'; // never sent anywhere: the site's API reads the studio's own sign-in cookie

const editor = { displayName: 'Studio editor', email: null } as unknown as User;

export const initAuth = (
  onAuthSuccess?: (user: User, token: string) => void,
  onAuthFailure?: (user: User | null) => void
) => {
  queueMicrotask(() => (canEdit ? onAuthSuccess?.(editor, TOKEN) : onAuthFailure?.(null)));
  return () => {};
};

async function toSignInPage(): Promise<never> {
  await fetch('/api/logout', {
    method: 'POST',
    credentials: 'same-origin',
    headers: { 'Content-Type': 'application/json' },
    body: '{}',
  }).catch(() => null);
  window.location.reload();
  return new Promise<never>(() => {});
}

/** Sign in as an editor: back to the site's password page, where the studio password signs in. */
export const googleSignIn = async (): Promise<{ user: User; accessToken: string }> => {
  if (canEdit) return { user: editor, accessToken: TOKEN };
  return toSignInPage();
};

export const getAccessToken = (): string | null => (canEdit ? TOKEN : null);
export const getCurrentGoogleUser = (): User | null => (canEdit ? editor : null);
export const clearCachedAccessToken = () => {};
export const logoutGoogle = async () => {
  await toSignInPage();
};
