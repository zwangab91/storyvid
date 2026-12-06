// Vercel Routing Middleware: the whole site is private. Every page, script, style and picture needs the studio's sign-in
// (the pw_studio cookie that POST /api/login sets, for the view or the studio password) or, for a read, the read token
// that Claude Code sessions send (Authorization: Bearer STUDIO_READ_TOKEN). The API under /api/ checks the same itself,
// so it is left out here. Paperwing's screens carry its prompts and the caterpillar pilot, which must not be public
// (CLAUDE.md, Stories).
//
// The cookie is checked exactly as paperwing/webapp/hosted.py (Auth.role) signs it: "<role>.<expiry>.<hmac>", the
// HMAC-SHA256 of "<role>.<expiry>" under sha256("paperwing-studio-session\0<secret>\0<edit>\0<view>"), hex.
// tests/test_middleware.py runs this file against tokens made by the Python code.
//
// Plain TypeScript with no imports, so Vercel bundles it as it is and Node can run it in the tests (--experimental-strip-types).

export const config = {
  runtime: 'nodejs',
  matcher: ['/((?!api/).*)'],
};

const COOKIE = 'pw_studio';
const enc = new TextEncoder();

function env(name: string): string {
  return (typeof process !== 'undefined' && process.env && process.env[name]) || '';
}

function hex(buf: ArrayBuffer): string {
  return Array.from(new Uint8Array(buf), (b) => b.toString(16).padStart(2, '0')).join('');
}

function same(a: string, b: string): boolean {
  if (a.length !== b.length) return false;
  let d = 0;
  for (let i = 0; i < a.length; i++) d |= a.charCodeAt(i) ^ b.charCodeAt(i);
  return d === 0;
}

async function sha256(text: string): Promise<ArrayBuffer> {
  return crypto.subtle.digest('SHA-256', enc.encode(text));
}

function cookieValue(header: string | null, name: string): string | null {
  for (const part of (header || '').split(';')) {
    const i = part.indexOf('=');
    if (i > 0 && part.slice(0, i).trim() === name) return part.slice(i + 1).trim();
  }
  return null;
}

export async function roleOf(request: Request, now: number = Date.now() / 1000): Promise<string | null> {
  const edit = env('STUDIO_PASSWORD');
  const view = env('STUDIO_VIEW_PASSWORD');
  const value = cookieValue(request.headers.get('cookie'), COOKIE);
  if (value) {
    const parts = value.split('.');
    if (parts.length === 3 && (parts[0] === 'edit' || parts[0] === 'view') && /^\d+$/.test(parts[1])) {
      const raw = await sha256(['paperwing-studio-session', env('STUDIO_SESSION_SECRET'), edit, view].join('\0'));
      const key = await crypto.subtle.importKey('raw', raw, { name: 'HMAC', hash: 'SHA-256' }, false, ['sign']);
      const want = hex(await crypto.subtle.sign('HMAC', key, enc.encode(`${parts[0]}.${parts[1]}`)));
      const live = Number(parts[1]) >= now;
      if (same(parts[2], want) && live && !(parts[0] === 'edit' && !edit)) return parts[0];
    }
  }
  const token = env('STUDIO_READ_TOKEN');
  const auth = (request.headers.get('authorization') || '').trim();
  const m = /^bearer\s+(.+)$/i.exec(auth);
  if (token && m && (request.method === 'GET' || request.method === 'HEAD')) {
    if (same(hex(await sha256(m[1].trim())), hex(await sha256(token)))) return 'read';
  }
  return null;
}

const SIGN_IN = `<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Paperwing Studio</title>
<meta name="robots" content="noindex"></head>
<body style="margin:0;background:#FAFAF8;color:#18181B;font:15px/1.5 system-ui,-apple-system,sans-serif">
<form style="max-width:380px;margin:18vh auto;padding:32px;background:#fff;border:1px solid #E4E1DA;border-radius:16px">
<h1 style="font:600 24px Georgia,serif;margin:0 0 6px">Paperwing Studio</h1>
<p style="margin:0 0 18px;color:#57534E">Sign in to open the studio.</p>
<input type="password" autocomplete="current-password" placeholder="Password" required autofocus
 style="width:100%;box-sizing:border-box;padding:10px 12px;border:1px solid #D6D3CC;border-radius:10px;font:inherit">
<button style="margin-top:12px;width:100%;padding:10px;border:0;border-radius:10px;background:#18181B;color:#fff;font:600 15px system-ui,sans-serif;cursor:pointer">Sign in</button>
<p id="err" style="color:#B91C1C;margin:10px 0 0;min-height:1.5em"></p></form>
<script>
const f = document.querySelector('form'), err = document.getElementById('err');
f.addEventListener('submit', async (ev) => {
  ev.preventDefault(); err.textContent = '';
  const r = await fetch('/api/login', { method: 'POST', credentials: 'same-origin',
    headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ password: f.querySelector('input').value }) }).catch(() => null);
  if (r && r.ok) return location.reload();
  const b = r ? await r.json().catch(() => ({})) : {};
  err.textContent = b.error || 'Could not sign in.';
});
</script></body></html>`;

export default async function middleware(request: Request): Promise<Response> {
  const open = !env('STUDIO_PASSWORD') && !env('STUDIO_VIEW_PASSWORD'); // a local preview with no passwords
  if (open || (await roleOf(request))) {
    return new Response(null, { headers: { 'x-middleware-next': '1' } }); // what next() from @vercel/functions returns
  }
  const page = (request.headers.get('accept') || '').includes('text/html');
  return page
    ? new Response(SIGN_IN, {
        status: 401,
        headers: { 'content-type': 'text/html; charset=utf-8', 'cache-control': 'no-store', 'x-robots-tag': 'noindex' },
      })
    : new Response('Sign in to open the studio.', { status: 401, headers: { 'cache-control': 'no-store' } });
}
