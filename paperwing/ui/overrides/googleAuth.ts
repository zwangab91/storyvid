// Replaces upstream src/utils/googleAuth.ts. Google Drive sign-in is tied to AI Studio's Firebase project and its
// domain; here projects live in the repository instead, so sign-in is off and the Drive buttons explain why.
import type { User } from 'firebase/auth';

export const SCOPES = ['https://www.googleapis.com/auth/drive.file'];

const OFF = 'Google Drive sign-in is not available on this site: projects are saved in the storyvid repository.';

export const initAuth = (
  _onAuthSuccess?: (user: User, token: string) => void,
  onAuthFailure?: (user: User | null) => void
) => {
  queueMicrotask(() => onAuthFailure?.(null));
  return () => {};
};

export const googleSignIn = async (): Promise<{ user: User; accessToken: string }> => {
  throw new Error(OFF);
};

export const getAccessToken = (): string | null => null;
export const getCurrentGoogleUser = (): User | null => null;
export const clearCachedAccessToken = () => {};
export const logoutGoogle = async () => {};
