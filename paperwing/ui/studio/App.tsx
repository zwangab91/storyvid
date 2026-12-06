// The studio (docs/STUDIO.md). Routes live in the URL hash:
//   #/                     Your films (Simple.tsx): what the owner uses
//   #/film/<key>           a film: watch it, check each scene, make the changes
//   #/advanced[/film/<key>[/<tab>[/<scene index>]]]  the detailed views: Library, scenes with takes and notes,
//                          Paperwing's Screening and Story screens, versions, experiments, the Golden Master
import { useCallback, useEffect, useState } from 'react';
import { ApiError, api, type Auth, type Library as LibraryData } from './api';
import FilmPage from './FilmPage';
import Library from './Library';
import SignIn from './SignIn';
import { SimpleFilm, SimpleLibrary } from './Simple';
import { Notice, Spinner } from './ui';

export type Tab = 'scenes' | 'screening' | 'story' | 'versions';
export interface Route {
  film?: string;
  tab: Tab;
  scene?: number;
  advanced?: boolean;
}

const TABS: Tab[] = ['scenes', 'screening', 'story', 'versions'];

export function parseHash(hash: string): Route {
  let parts = hash.replace(/^#\/?/, '').split('/').filter(Boolean).map(decodeURIComponent);
  const advanced = parts[0] === 'advanced';
  if (advanced) parts = parts.slice(1);
  if (parts[0] !== 'film' || !parts[1]) return { tab: 'scenes', advanced };
  const tab = (TABS as string[]).includes(parts[2]) ? (parts[2] as Tab) : 'scenes';
  const scene = parts[3] && /^\d+$/.test(parts[3]) ? Number(parts[3]) : undefined;
  return { film: parts[1], tab, scene, advanced };
}

/** A link within the detailed views (#/advanced/...); the simple screens build their own. */
export function href(r: Route): string {
  if (!r.film) return '#/advanced';
  let h = `#/advanced/film/${encodeURIComponent(r.film)}`;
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
    if (route.advanced) window.scrollTo(0, 0);
  }, [route.advanced, route.film]);

  useEffect(() => {
    document.title = route.film
      ? `${lib?.films.find((f) => f.key === route.film)?.title ?? route.film} · Paperwing Studio`
      : 'Paperwing Studio';
  }, [route.film, lib]);

  const refresh = useCallback(() => setStamp((n) => n + 1), []);

  if (needLogin) {
    return (
      <Shell auth={auth} advanced={route.advanced} onSignIn={() => setSignIn(true)} onSignOut={refresh}>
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
    <Shell auth={auth} advanced={route.advanced} onSignIn={() => setSignIn(true)} onSignOut={refresh}>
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
      {lib && !route.advanced && !route.film && <SimpleLibrary lib={lib} />}
      {lib && !route.advanced && route.film && (
        <SimpleFilm
          key={route.film}
          filmKey={route.film}
          canEditSite={auth?.role === 'edit'}
          onSignIn={() => setSignIn(true)}
          onChanged={refresh}
        />
      )}
      {lib && route.advanced && !route.film && <Library lib={lib} />}
      {lib && route.advanced && route.film && (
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
  advanced,
  children,
  onSignIn,
  onSignOut,
}: {
  auth: Auth | null;
  advanced?: boolean;
  children: React.ReactNode;
  onSignIn: () => void;
  onSignOut: () => void;
}) {
  return (
    <div className="min-h-screen bg-[#FAFAF8]">
      <header className="border-b border-[#E4E1DA] bg-white/80 backdrop-blur">
        <div className="mx-auto flex max-w-6xl items-center justify-between gap-4 px-4 py-3 sm:px-8">
          <a href={advanced ? '#/advanced' : '#/'} className="flex items-baseline gap-2 text-[#18181B] no-underline">
            <span className="font-display text-xl font-semibold">Paperwing Studio</span>
            {advanced && <span className="font-mono text-[11px] uppercase tracking-[0.08em] text-[#B92E20]">Advanced</span>}
          </a>
          <div className="flex items-center gap-3 text-sm">
            {advanced && (
              <a href="#/" className="text-[#57534E] underline hover:text-[#18181B]">
                Simple view
              </a>
            )}
            {auth?.role === 'edit' ? (
              <button
                className="rounded-lg px-2 py-1 text-[#57534E] hover:bg-[#F2F0EB] hover:text-[#18181B]"
                onClick={async () => {
                  await api.logout().catch(() => null);
                  onSignOut();
                }}
              >
                Sign out
              </button>
            ) : (
              <button
                className="rounded-[10px] border border-[#18181B] px-3 py-1.5 font-semibold hover:bg-[#18181B] hover:text-white"
                onClick={onSignIn}
              >
                Sign in
              </button>
            )}
          </div>
        </div>
      </header>
      <main>{children}</main>
      <footer className="mx-auto max-w-6xl px-4 py-10 text-xs text-[#A8A29E] sm:px-8">
        {advanced ? (
          <>
            Paperwing's own screens are at{' '}
            <a className="underline" href="/paperwing/">
              /paperwing/
            </a>
            ; the retired classic page at{' '}
            <a className="underline" href="/classic/">
              /classic/
            </a>
            .
          </>
        ) : (
          <a className="underline" href="#/advanced">
            Advanced view
          </a>
        )}
      </footer>
    </div>
  );
}
