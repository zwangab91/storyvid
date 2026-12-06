// The studio: a Library of films, and a page per film (docs/STUDIO.md). Routes live in the URL hash:
//   #/                                   the Library
//   #/film/<key>[/<tab>[/<scene index>]]  a film: tabs scenes (default), screening, story, versions
import { useCallback, useEffect, useState } from 'react';
import { ApiError, api, type Auth, type Library as LibraryData } from './api';
import FilmPage from './FilmPage';
import Library from './Library';
import SignIn from './SignIn';
import { Notice, Spinner } from './ui';

export type Tab = 'scenes' | 'screening' | 'story' | 'versions';
export interface Route {
  film?: string;
  tab: Tab;
  scene?: number;
}

const TABS: Tab[] = ['scenes', 'screening', 'story', 'versions'];

export function parseHash(hash: string): Route {
  const parts = hash.replace(/^#\/?/, '').split('/').filter(Boolean).map(decodeURIComponent);
  if (parts[0] !== 'film' || !parts[1]) return { tab: 'scenes' };
  const tab = (TABS as string[]).includes(parts[2]) ? (parts[2] as Tab) : 'scenes';
  const scene = parts[3] && /^\d+$/.test(parts[3]) ? Number(parts[3]) : undefined;
  return { film: parts[1], tab, scene };
}

export function href(r: Route): string {
  if (!r.film) return '#/';
  let h = `#/film/${encodeURIComponent(r.film)}`;
  if (r.tab !== 'scenes' || r.scene) h += `/${r.tab}`;
  if (r.scene) h += `/${r.scene}`;
  return h;
}

export function go(r: Route) {
  window.location.hash = href(r);
}

export default function App() {
  const [route, setRoute] = useState<Route>(() => parseHash(window.location.hash));
  const [lib, setLib] = useState<LibraryData | null>(null);
  const [auth, setAuth] = useState<Auth | null>(null);
  const [needLogin, setNeedLogin] = useState(false);
  const [signIn, setSignIn] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [stamp, setStamp] = useState(0);

  useEffect(() => {
    const on = () => setRoute(parseHash(window.location.hash));
    window.addEventListener('hashchange', on);
    return () => window.removeEventListener('hashchange', on);
  }, []);

  const loadLibrary = useCallback(async () => {
    try {
      const l = await api.library();
      setLib(l);
      setAuth(l.auth);
      setNeedLogin(false);
      setError(null);
    } catch (e) {
      if (e instanceof ApiError && e.status === 401) {
        setNeedLogin(true);
        setAuth(e.body?.auth ?? null);
      } else setError((e as Error).message);
    }
  }, []);

  useEffect(() => {
    loadLibrary();
  }, [loadLibrary, stamp]);

  useEffect(() => {
    document.title = route.film
      ? `${lib?.films.find((f) => f.key === route.film)?.title ?? route.film} · Paperwing Studio`
      : 'Paperwing Studio';
  }, [route.film, lib]);

  const refresh = useCallback(() => setStamp((n) => n + 1), []);

  if (needLogin) {
    return (
      <Shell auth={auth} onSignIn={() => setSignIn(true)} onSignOut={refresh}>
        <div className="mx-auto max-w-md py-16">
          <SignIn
            title="Sign in to open the studio"
            onDone={(a) => {
              setAuth(a);
              refresh();
            }}
          />
        </div>
      </Shell>
    );
  }

  return (
    <Shell auth={auth} onSignIn={() => setSignIn(true)} onSignOut={refresh}>
      {error && (
        <div className="mx-auto max-w-6xl px-4 pt-6 sm:px-8">
          <Notice tone="error">The studio could not load: {error}</Notice>
        </div>
      )}
      {!lib && !error && (
        <div className="mx-auto max-w-6xl px-4 sm:px-8">
          <Spinner label="Opening the library…" />
        </div>
      )}
      {lib && !route.film && <Library lib={lib} />}
      {lib && route.film && (
        <FilmPage
          key={route.film}
          route={route}
          lib={lib}
          auth={auth}
          onSignIn={() => setSignIn(true)}
          onLibraryChanged={refresh}
        />
      )}
      {signIn && (
        <SignIn
          modal
          title="Sign in to edit"
          onClose={() => setSignIn(false)}
          onDone={(a) => {
            setAuth(a);
            setSignIn(false);
            refresh();
          }}
        />
      )}
    </Shell>
  );
}

function Shell({
  auth,
  children,
  onSignIn,
  onSignOut,
}: {
  auth: Auth | null;
  children: React.ReactNode;
  onSignIn: () => void;
  onSignOut: () => void;
}) {
  return (
    <div className="min-h-screen bg-[#FAFAF8]">
      <header className="border-b border-[#E4E1DA] bg-white/80 backdrop-blur">
        <div className="mx-auto flex max-w-[1400px] items-center justify-between gap-4 px-4 py-3 sm:px-8">
          <a href="#/" className="flex items-baseline gap-2 text-[#18181B] no-underline">
            <span className="font-display text-xl font-semibold">Paperwing Studio</span>
          </a>
          <div className="flex items-center gap-3 text-sm">
            {auth?.role === 'edit' ? (
              <>
                <span className="hidden font-mono text-xs text-[#1F5F39] sm:inline">signed in · can edit</span>
                <button
                  className="rounded-lg px-2 py-1 text-[#57534E] hover:bg-[#F2F0EB] hover:text-[#18181B]"
                  onClick={async () => {
                    await api.logout().catch(() => null);
                    onSignOut();
                  }}
                >
                  Sign out
                </button>
              </>
            ) : (
              <>
                <span className="hidden font-mono text-xs text-[#57534E] sm:inline">view only</span>
                <button
                  className="rounded-[10px] border border-[#18181B] px-3 py-1.5 font-semibold hover:bg-[#18181B] hover:text-white"
                  onClick={onSignIn}
                >
                  Sign in to edit
                </button>
              </>
            )}
          </div>
        </div>
      </header>
      <main>{children}</main>
      <footer className="mx-auto max-w-[1400px] px-4 py-10 text-xs text-[#57534E] sm:px-8">
        Paperwing's pipeline, unchanged, with a studio's reviews around it. Paperwing's own screens are at{' '}
        <a className="underline" href="/paperwing/">
          /paperwing/
        </a>
        ; the retired classic page at{' '}
        <a className="underline" href="/classic/">
          /classic/
        </a>
        .
      </footer>
    </div>
  );
}
