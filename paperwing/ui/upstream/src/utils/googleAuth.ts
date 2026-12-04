import { getApps, initializeApp } from 'firebase/app';
import {
  getAuth,
  GoogleAuthProvider,
  onAuthStateChanged,
  signInWithPopup,
  type User,
} from 'firebase/auth';
import firebaseConfig from '../../firebase-applet-config.json';

export const SCOPES = ['https://www.googleapis.com/auth/drive.file'];

const app = getApps().length > 0 ? getApps()[0] : initializeApp(firebaseConfig);
const auth = getAuth(app);

const provider = new GoogleAuthProvider();
for (const scope of SCOPES) {
  provider.addScope(scope);
}
provider.setCustomParameters({
  prompt: 'consent select_account',
  include_granted_scopes: 'true',
});

// Track whether an interactive sign-in popup is currently in flight
let isSigningIn = false;
// Strictly in-memory OAuth access token cache (never stored in localStorage/sessionStorage)
let cachedAccessToken: string | null = null;
let cachedUser: User | null = null;

export const initAuth = (
  onAuthSuccess?: (user: User, token: string) => void,
  onAuthFailure?: (user: User | null) => void
) => {
  return onAuthStateChanged(auth, (user: User | null) => {
    cachedUser = user;
    if (user) {
      if (cachedAccessToken) {
        onAuthSuccess?.(user, cachedAccessToken);
      } else if (!isSigningIn) {
        cachedAccessToken = null;
        onAuthFailure?.(user);
      }
    } else {
      cachedAccessToken = null;
      onAuthFailure?.(null);
    }
  });
};

export const googleSignIn = async (): Promise<{ user: User; accessToken: string }> => {
  try {
    isSigningIn = true;
    const result = await signInWithPopup(auth, provider);
    const credential = GoogleAuthProvider.credentialFromResult(result);
    if (!credential?.accessToken) {
      throw new Error('Could not obtain Google Drive access token. Please try signing in again.');
    }

    // Verify that the Google Drive permission checkbox was actually granted on the consent screen
    const verifyRes = await fetch(
      'https://www.googleapis.com/drive/v3/files?pageSize=1&fields=files(id)&spaces=drive',
      {
        headers: { Authorization: `Bearer ${credential.accessToken}` },
      }
    );
    if (verifyRes.status === 403) {
      const errBody = await verifyRes.text().catch(() => '');
      if (
        errBody.includes('ACCESS_TOKEN_SCOPE_INSUFFICIENT') ||
        errBody.toLowerCase().includes('insufficient authentication scopes')
      ) {
        cachedAccessToken = null;
        throw new Error(
          'Google Drive permission was not granted on the sign-in screen. Click "Sign in with Google" again and make sure to check the Google Drive access checkbox before clicking Continue.'
        );
      }
    }

    cachedAccessToken = credential.accessToken;
    cachedUser = result.user;
    return { user: result.user, accessToken: cachedAccessToken };
  } finally {
    isSigningIn = false;
  }
};

export const getAccessToken = (): string | null => cachedAccessToken;

export const getCurrentGoogleUser = (): User | null => cachedUser;

export const clearCachedAccessToken = () => {
  cachedAccessToken = null;
};

export const logoutGoogle = async () => {
  cachedAccessToken = null;
  cachedUser = null;
  await auth.signOut();
};
